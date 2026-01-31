import cv2
import numpy as np
import time
import datetime
from collections import deque
import sys
import os
import threading
import queue

# Add the parent directory to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app.face_engine as face_engine
import app.processor as processor
import app.logic_gate as logic_gate
from app.ui_elements import AuraUI
import utils.logger as research_logger

# --- CONSTANTS ---
BUFFER_SIZE = 900 # 30s buffer
WINDOW_SIZE_SECONDS = 25.0
WINDOW_SIZE_FRAMES = int(30 * WINDOW_SIZE_SECONDS)
SQI_THRESHOLD = 0.293

class ProcessingThread(threading.Thread):
    def __init__(self):
        super().__init__()
        self.daemon = True
        self.running = True
        self.input_queue = queue.Queue(maxsize=1)
        self.output_queue = queue.Queue(maxsize=1)
        
    def run(self):
        while self.running:
            try:
                # Block for input
                try:
                    data = self.input_queue.get(timeout=0.1)
                except queue.Empty:
                    continue
                
                # Check unpacking size
                bg_buffer_in = None
                
                if len(data) == 7:
                    r_signal, g_signal, b_signal, timestamps, avg_bpm, grid_buffer, bg_buffer_in = data
                    
                    # Dynamic Spatial Pruning (Processor side)
                    if grid_buffer and len(grid_buffer) == len(timestamps):
                        r_opt, g_opt, b_opt = processor.spatial_integration(grid_buffer, timestamps)
                        if len(r_opt) > 0:
                            r_signal = r_opt; g_signal = g_opt; b_signal = b_opt
                            
                elif len(data) == 6:
                    r_signal, g_signal, b_signal, timestamps, avg_bpm, grid_buffer = data
                    if grid_buffer and len(grid_buffer) == len(timestamps):
                        r_opt, g_opt, b_opt = processor.spatial_integration(grid_buffer, timestamps)
                        if len(r_opt) > 0:
                            r_signal = r_opt; g_signal = g_opt; b_signal = b_opt
                else:
                    r_signal, g_signal, b_signal, timestamps, avg_bpm = data
                
                # Run Tri-Algorithm Consensus Pipeline
                bpm, confidence, pslr, snr, method_used, status = processor.process_signal_consensus(r_signal, g_signal, b_signal, bg_buffer_in, timestamps, avg_bpm)
                
                self.output_queue.put((bpm, confidence, pslr, snr, method_used, status))
                
            except Exception as e:
                print(f"Processing Error: {e}")

def main():
    # Initialize UI
    ui = AuraUI()
    
    # Initialize Camera
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error: Could not open camera.")
        return

    # Start Processing Thread
    processor_thread = ProcessingThread()
    processor_thread.start()
    
    # Buffers
    r_buffer = deque(maxlen=BUFFER_SIZE)
    g_buffer = deque(maxlen=BUFFER_SIZE)
    b_buffer = deque(maxlen=BUFFER_SIZE)
    time_buffer = deque(maxlen=BUFFER_SIZE)
    grid_buffer = deque(maxlen=BUFFER_SIZE)
    bg_buffer = deque(maxlen=BUFFER_SIZE)
    
    # State
    current_bpm = 0.0
    current_confidence = 0.0
    current_pslr = 0.0
    current_snr = 0.0
    current_status = "INITIALIZING"
    current_amp = 0.0
    last_valid_bpm = 0.0
    post_calibration_frame_count = 0
    
    # Processing State for Timer Sync
    is_processing = False
    
    # 25-Second Accuracy Anchor State
    bpm_history = deque(maxlen=int(25.0 * 1)) # Approx 1 sample per second of valid BPMs? 
    # Actually, main loop updates display 30fps but processor runs every 1s (sliding window).
    # We should track valid BPMs to compute rolling average.
    
    # Stability Lock State
    stability_buffer = deque(maxlen=5) # 5 seconds of BPMs (1 update/sec)
    
    # Anti-Jitter Smoothing Buffer
    bpm_smoothing_buffer = deque(maxlen=5)
    
    print("AuraPulse initialized (Clinical Precision Mode + Tri-Algo Consensus). Starting main loop...")
    print(f"Waiting for {WINDOW_SIZE_SECONDS}s of data...")
    
    start_time = time.time()
    
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret or frame is None:
            continue
            
        frame = cv2.flip(frame, 1)
        current_time = time.time()
        elapsed_time = current_time - start_time
        
        # 1. Landmark-Based Skin Segmentation
        landmarks_list = face_engine.get_landmarks(frame)
        
        display_frame = frame.copy()
        
        # For sweep effect
        face_rect = None
        mask = None
        wireframe_layer = None
        
        # --- MULTI-FACE LOCK ---
        if landmarks_list and len(landmarks_list) > 1:
            # "SYSTEM HALTED: SINGLE SUBJECT ONLY"
            if int(time.time() * 2) % 2 == 0: # Flash at 2Hz
                cv2.putText(display_frame, "SYSTEM HALTED: SINGLE SUBJECT ONLY", (30, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            
            # Hard Lock
            current_bpm = 0.0
            current_status = "MULTI_FACE_ERROR"
            
            # Still render the UI but with locked state
            ui_state = {
                'bpm': 0, 
                'definitive_lock': False,
                'definitive_bpm': 0,
                'recalibrating': False,
                'timer_active': False,
                'remaining_time': 0,
                'elapsed_total': elapsed_time,
                'snr': 0,
                'sqi': 0,
                'stability_score': 0,
                'has_waveform_data': False,
                'dnn_loaded': True,
                'face_detected': True,
                'signal_lost': True
            }
            
            # Render Dashboard
            h_frame, w_frame, _ = display_frame.shape
            dashboard = ui.render_dashboard(h_frame, ui_state)
            final_frame = ui.combine_frame_and_dashboard(display_frame, dashboard)
            
            cv2.imshow('AuraPulse (Clinical Mode)', final_frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
            continue

        landmarks = landmarks_list[0] if landmarks_list else None
        
        if landmarks:
            # Get Wireframe Layer (Black background with cyan lines)
            wireframe_layer = face_engine.draw_dynamic_wireframe(display_frame, landmarks)
            
            rgb_mean, mask = face_engine.extract_skin_signal(frame, landmarks)
            
            # Extract 10x10 Grid for Spatial Pruning
            grid_data = face_engine.extract_roi_grid(frame, landmarks)
            
            # Extract Background ROI for APON
            bg_data = face_engine.extract_background_roi(frame, landmarks)
            
            # Calculate face rect for UI sweep
            if mask is not None:
                x, y, w, h = cv2.boundingRect(mask)
                # Expand slightly to cover full face
                face_rect = (x, y, w, h)
            
            if rgb_mean is not None:
                # Extract RGB Channels
                # extract_skin_signal returns (R, G, B)
                r_val = rgb_mean[0]
                g_val = rgb_mean[1]
                b_val = rgb_mean[2]
                
                r_buffer.append(r_val)
                g_buffer.append(g_val)
                b_buffer.append(b_val)
                time_buffer.append(current_time)
                grid_buffer.append(grid_data)
                bg_buffer.append(bg_data)
        else:
             wireframe_layer = None
        
        # 2. Process Data (Clinical Buffer logic)
        # BATCH PROCESSING: Trigger ONLY when buffer is full (25s)
        is_filling_buffer = len(g_buffer) < WINDOW_SIZE_FRAMES
        
        if not is_filling_buffer:
            # Buffer is full (25s window complete)
            # Send to processor
            if processor_thread.input_queue.empty():
                r_window = list(r_buffer)
                g_window = list(g_buffer)
                b_window = list(b_buffer)
                t_window = list(time_buffer)
                grid_window = list(grid_buffer)
                bg_window = list(bg_buffer)
                
                # Calculate rolling average for anchor
                avg_bpm = 0
                if len(bpm_history) > 0:
                    avg_bpm = sum(bpm_history) / len(bpm_history)
                    
                processor_thread.input_queue.put((r_window, g_window, b_window, t_window, avg_bpm, grid_window, bg_window))
                
                # Set Processing Flag
                is_processing = True
                
                # CLEAR BUFFERS IMMEDIATELY to start next window
                # "Prevent 'Peak Pulling' by clearing the buffer every time a new 25s window starts."
                r_buffer.clear()
                g_buffer.clear()
                b_buffer.clear()
                time_buffer.clear()
                grid_buffer.clear()
                bg_buffer.clear()
                
                # Note: Result retrieval happens in next loop iteration or when ready
        
        # 3. Check for Results
        try:
            result = processor_thread.output_queue.get_nowait()
            bpm, confidence, pslr, snr, method_used, status = result
            
            # Update State with NEW RESULT (Locked)
            is_processing = False
            
            # Handle DEAD/NO SIGNAL
            if status == "DEAD/NO SIGNAL":
                current_bpm = 0.0
                current_confidence = 0.0
                current_status = "NO SIGNAL"
                current_pslr = 0.0
                current_snr = 0.0
                bpm_smoothing_buffer.clear()
            
            elif status == "LOW PSLR":
                # "Only lock the BPM if Peak-to-Side-Lobe Ratio (PSLR) > 2.5"
                # If PSLR is low, we DO NOT update the locked BPM.
                # We keep the previous valid BPM (Lock remains).
                current_status = "LOW CONFIDENCE" # User friendly
                current_pslr = pslr
                current_snr = snr
                # current_bpm remains unchanged (Locked)
                
            elif status == "BPM (LOW CONFIDENCE)":
                # Handle legacy status if any
                current_bpm = bpm
                current_confidence = confidence
                current_status = "LOW CONFIDENCE"
            else:
                # Valid Result
                bpm = processor.apply_physiological_filter(bpm, last_valid_bpm, pslr)
                
                current_bpm = bpm
                current_confidence = confidence 
                current_pslr = pslr
                current_snr = snr
                current_status = status
                
                if bpm > 0:
                    last_valid_bpm = bpm
                    bpm_history.append(bpm)
            
        except queue.Empty:
            pass
        
        # 4. Display
        # Draw Biometric Sweep (UI Polish) - Localized to Face (X-Ray Effect)
        display_frame = ui.draw_xray_sweep(display_frame, wireframe_layer, face_rect, mask)
        
        # Construct UI State for Dashboard
        # "Timer Sync": Show countdown until next update
        # Remove artificial hold at 0.0s to allow seamless loop
        # The BPM display remains "Locked" on the previous value until new result arrives.
        time_remaining = max(0.0, WINDOW_SIZE_SECONDS - (len(g_buffer) / 30.0))
        
        ui_state = {
            'bpm': current_bpm,
            'definitive_lock': False,
            'definitive_bpm': 0,
            'recalibrating': False, # We handle this via timer
            'timer_active': True,
            'remaining_time': time_remaining,
            'elapsed_total': elapsed_time,
            'snr': current_snr,
            'sqi': current_pslr,
            'stability_score': current_confidence, # EEMD Reconstruction Error
            'has_waveform_data': False,
            'dnn_loaded': True,
            'face_detected': landmarks is not None,
            'signal_lost': current_status == "NO SIGNAL"
        }
        
        # Render Dashboard
        h_frame, w_frame, _ = display_frame.shape
        dashboard = ui.render_dashboard(h_frame, ui_state)
        
        # Combine
        final_frame = ui.combine_frame_and_dashboard(display_frame, dashboard)
        
        cv2.imshow('AuraPulse (Clinical Mode)', final_frame)
        
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
            
    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
