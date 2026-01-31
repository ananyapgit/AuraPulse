import cv2
import numpy as np

class AuraUI:
    def __init__(self):
        self.dashboard_width = 250
        # Colors (BGR)
        self.COLOR_BG = (5, 5, 15)  # Very dark background
        self.COLOR_CYAN = (0, 255, 255)
        self.COLOR_GREY = (150, 150, 150)
        self.COLOR_DARK_GREY = (50, 50, 50)
        self.COLOR_GREEN = (0, 255, 0)
        self.COLOR_RED = (0, 0, 255)
        self.COLOR_BLUE = (255, 0, 0)
        self.COLOR_YELLOW = (255, 255, 0)
        self.COLOR_LIGHT_GREY = (200, 200, 200)
        
    def draw_face_overlays(self, frame, face_rect, klt_features=None):
        """Draw face rectangle, ROIs, and KLT features on the main frame"""
        if face_rect is not None:
            x, y, w, h = face_rect
            cv2.rectangle(frame, (x, y), (x + w, y + h), self.COLOR_GREEN, 2)
            
            # Forehead ROI
            forehead_y1 = y + int(h * 0.15) # Match actual ROI logic (approx visualization)
            forehead_y2 = y + int(h * 0.25) # Just show a strip
            # Correct logic: 0.00-0.15 is the extraction zone. We draw it there.
            forehead_y1 = y
            forehead_y2 = y + int(h * 0.15)
            cv2.rectangle(frame, (x + int(w * 0.30), forehead_y1), 
                       (x + int(w * 0.70), forehead_y2), self.COLOR_BLUE, 2)
            
            # Cheek ROIs (Malar) - Match exact extraction coordinates
            cheek_y1 = y + int(h * 0.54)
            cheek_y2 = y + int(h * 0.65)
            
            # Left (Patient Right)
            cv2.rectangle(frame, (x + int(w * 0.22), cheek_y1), 
                       (x + int(w * 0.38), cheek_y2), self.COLOR_RED, 2)
            
            # Right (Patient Left)
            cv2.rectangle(frame, (x + int(w * 0.62), cheek_y1), 
                       (x + int(w * 0.78), cheek_y2), self.COLOR_RED, 2)
                       
        if klt_features is not None:
             for pt in klt_features:
                 cv2.circle(frame, (int(pt[0]), int(pt[1])), 2, self.COLOR_GREEN, -1)
    
    def draw_landmark_grid_overlays(self, frame, face_polygon, left_eye_polygon, right_eye_polygon, grid_cells):
        if face_polygon is not None and len(face_polygon) >= 3:
            cv2.polylines(frame, [face_polygon], True, self.COLOR_YELLOW, 2)
        if left_eye_polygon is not None and len(left_eye_polygon) >= 3:
            cv2.polylines(frame, [left_eye_polygon], True, self.COLOR_RED, 1)
        if right_eye_polygon is not None and len(right_eye_polygon) >= 3:
            cv2.polylines(frame, [right_eye_polygon], True, self.COLOR_RED, 1)
        if grid_cells is not None:
            for i, cell in enumerate(grid_cells):
                x1, y1, x2, y2 = cell["rect"]
                color = self.COLOR_BLUE if cell.get("pixels", 0) > 0 else self.COLOR_DARK_GREY
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 1)
    
    def draw_forehead_roi(self, frame, rect):
        x1, y1, x2, y2 = rect
        cv2.rectangle(frame, (x1, y1), (x2, y2), self.COLOR_CYAN, 2)
    
    def draw_landmark_points(self, frame, face_landmarks, width, height, step=10):
        if face_landmarks is None:
            return
        pts = []
        for i, lm in enumerate(face_landmarks.landmark):
            if i % max(1, step) == 0:
                x = int(lm.x * width)
                y = int(lm.y * height)
                pts.append((x, y))
        for (x, y) in pts:
            cv2.circle(frame, (x, y), 1, self.COLOR_LIGHT_GREY, -1)
    
    def draw_cheek_rois(self, frame, left_info, right_info):
        if left_info is not None and "polygon" in left_info:
            cv2.polylines(frame, [left_info["polygon"]], True, self.COLOR_BLUE, 2)
            px = left_info.get("pixels", 0)
            x1, y1 = left_info["polygon"][0]
            cv2.putText(frame, f"L:{px}", (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.COLOR_BLUE, 1)
        if right_info is not None and "polygon" in right_info:
            cv2.polylines(frame, [right_info["polygon"]], True, self.COLOR_BLUE, 2)
            px = right_info.get("pixels", 0)
            x1, y1 = right_info["polygon"][1]
            cv2.putText(frame, f"R:{px}", (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.COLOR_BLUE, 1)
                 
    def render_dashboard(self, height, ui_state):
        """
        Render the side dashboard with BPM, timer, and waveform.
        ui_state is a dictionary containing:
            - bpm: current BPM value (int/float)
            - definitive_lock: bool
            - definitive_bpm: int/float
            - recalibrating: bool
            - timer_active: bool
            - remaining_time: float
            - elapsed_total: float (time since initialization)
            - snr: float
            - has_waveform_data: bool
        """
        dashboard = np.zeros((height, self.dashboard_width, 3), dtype=np.uint8)
        dashboard[:] = self.COLOR_BG
        
        bpm = ui_state.get('bpm', 0)
        face_detected = ui_state.get('face_detected', False)
        definitive_lock = ui_state.get('definitive_lock', False)
        definitive_bpm = ui_state.get('definitive_bpm', 0)
        recalibrating = ui_state.get('recalibrating', False)
        signal_lost = ui_state.get('signal_lost', False)
        signal_low = ui_state.get('signal_low', False)
        timer_active = ui_state.get('timer_active', False)
        remaining_time = ui_state.get('remaining_time', 15.0)
        elapsed_total = ui_state.get('elapsed_total', 0.0)
        snr = ui_state.get('snr', 0.0)
        has_waveform_data = ui_state.get('has_waveform_data', False)
        dnn_loaded = ui_state.get('dnn_loaded', False)
        
        cx = self.dashboard_width // 2
        
        stability_score = ui_state.get('stability_score', 0.0)
        
        # --- STATUS INDICATORS ---
        if dnn_loaded:
             cv2.putText(dashboard, "SYSTEM READY", (cx - 60, 25),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, self.COLOR_GREEN, 2)
        
        # --- BPM Display Logic ---
        
        # INITIALIZATION SILENCE: Do not display BPM until 5 seconds have elapsed
        should_display_bpm = elapsed_total >= 5.0
        
        bpm_text = "--"
        color = (100, 100, 100) # Default grey
        
        sqi = ui_state.get('sqi', 0.0)
        
        if definitive_lock and definitive_bpm > 0:
            # FINAL STATE: Freeze BPM, display 'DEFINITIVE'
            bpm_text = f"{definitive_bpm}"
            color = self.COLOR_CYAN
            cv2.putText(dashboard, "DEFINITIVE", (cx - 50, 80),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
            cv2.putText(dashboard, "Press R to Restart", (cx - 70, height - 60),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.COLOR_LIGHT_GREY, 1)
            cv2.putText(dashboard, "Press Q to Quit", (cx - 60, height - 40),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.COLOR_LIGHT_GREY, 1)
        
        elif signal_lost:
            # SIGNAL LOST state - black frame or zero mean
            bpm_text = "--"
            cv2.putText(dashboard, "RE-ALIGNING...", (cx - 60, 80),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 100, 100), 1)
                       
        elif not should_display_bpm:
            # Initialization period
            bpm_text = "--"
            cv2.putText(dashboard, "INITIALIZING...", (cx - 60, 80),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.COLOR_LIGHT_GREY, 1)

        elif sqi > 0.85:
             # HIGH CONFIDENCE - Green BPM
             bpm_text = f"{bpm:.1f}" if bpm > 0 else "--"
             color = self.COLOR_GREEN
             
        elif sqi >= 0.7:
             # STABILIZING - Amber Text
             bpm_text = f"{bpm:.1f}" if bpm > 0 else "--"
             color = self.COLOR_CYAN 
             cv2.putText(dashboard, "STABILIZING...", (cx - 60, 80),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.COLOR_YELLOW, 1)

        else:
             # SEARCHING - Low SQI (< 1.3)
             # TRUTH-GATING: Do NOT display fake BPM. Show '--'.
             bpm_text = f"{bpm:.1f}" if bpm > 0 else "--" # Show what we have if available (locked)
             if bpm <= 0: bpm_text = "--"
             color = (150, 150, 150) # Grey
             if not definitive_lock:
                 cv2.putText(dashboard, "ANALYZING RHYTHM...", (cx - 80, 80),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 100, 255), 1) # Red-ish text
            
        # Draw large BPM number
        # Adjust position based on text length to center it roughly
        text_offset = 40 if len(bpm_text) < 3 else 80
        cv2.putText(dashboard, bpm_text, (cx - text_offset, 130),
                   cv2.FONT_HERSHEY_SIMPLEX, 2.5, color, 3)
        cv2.putText(dashboard, "BPM", (cx - 30, 165),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, self.COLOR_GREY, 2)
                   
        # --- 25-SECOND WINDOW TIMER ---
        if timer_active and not definitive_lock:
            # Show countdown to next update
            timer_text = f"Next Update: {remaining_time:.1f}s"
            timer_color = self.COLOR_CYAN if remaining_time <= 5.0 else self.COLOR_LIGHT_GREY
            cv2.putText(dashboard, timer_text, (cx - 60, 55),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, timer_color, 1)
        
        # --- SIGNAL QUALITY BAR ---
        # SQI color coding: Green (>0.6), Yellow (0.3-0.6), Red (<0.293)
        sqi_value = sqi
        bar_x, bar_y = 20, 200
        bar_w, bar_h = self.dashboard_width - 40, 16
        cv2.rectangle(dashboard, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), self.COLOR_DARK_GREY, 1)
        fill_ratio = max(0.0, min(1.0, sqi_value))
        fill_w = int(bar_w * fill_ratio)
        if sqi_value > 0.6:
            bar_color = self.COLOR_GREEN
        elif sqi_value >= 0.3:
            bar_color = self.COLOR_YELLOW
        else:
            bar_color = self.COLOR_RED
        cv2.rectangle(dashboard, (bar_x, bar_y), (bar_x + fill_w, bar_y + bar_h), bar_color, -1)
        cv2.putText(dashboard, "Signal Quality", (bar_x, bar_y - 5), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, self.COLOR_GREY, 1)
        
        # --- STABILITY TIMER (High-quality consecutive seconds) ---
        stability_seconds = ui_state.get('stability_seconds', 0.0)
        stability_text = f"Stable: {stability_seconds:.1f}s"
        cv2.putText(dashboard, stability_text, (bar_x, bar_y + bar_h + 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.COLOR_LIGHT_GREY, 1)
 
        # --- DYNAMIC WAVEFORM SCALING ---
        # Sync waveform frequency with current BPM
        if has_waveform_data:
            waveform_data = ui_state.get('waveform_data', [])
            if len(waveform_data) < 2:
                return dashboard

            waveform_height = 100
            # If definitive lock, move up to make room for instructions
            waveform_y = height - waveform_height - 80 if definitive_lock else height - waveform_height - 10
            waveform_width = self.dashboard_width - 20
            waveform_x = 10
            
            # Draw waveform background
            cv2.rectangle(dashboard, (waveform_x, waveform_y),
                         (waveform_x + waveform_width, waveform_y + waveform_height),
                         (3, 3, 10), -1)
            cv2.rectangle(dashboard, (waveform_x, waveform_y),
                         (waveform_x + waveform_width, waveform_y + waveform_height),
                         (20, 20, 30), 1)
            cv2.putText(dashboard, "BVP Signal", (waveform_x, waveform_y - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, self.COLOR_GREY, 1)
            
            # Use definitive BPM if locked, otherwise current BPM (if valid and SNR good)
            target_bpm = definitive_bpm if definitive_lock else bpm
            target_snr = snr
            
            # Only draw if we have enough data
            if len(waveform_data) > 2:
                # Normalize data for display [0, 1]
                # Note: waveform_data is already normalized (mean 0, std 1) in main.py
                # But for display we need to fit it in the box.
                # std 1 means most data is between -3 and 3.
                
                # We take the last N points to fill the width
                points_to_show = min(len(waveform_data), 100) # Show last 100 points (~3.3s)
                display_data = waveform_data[-points_to_show:]
                
                # Re-normalize for display window to ensure it fits nicely
                min_val = min(display_data)
                max_val = max(display_data)
                range_val = max_val - min_val
                
                # Prevent zooming in on noise (Solid Block fix)
                # Nominal normalized range is ~4.0. We enforce min range of 2.0.
                if range_val < 2.0:
                    range_val = 2.0
                
                points = []
                for i, value in enumerate(display_data):
                    # Map value to [0, 1] then to height
                    # Invert Y because screen coordinates
                    norm_val = (value - min_val) / range_val
                    
                    x = waveform_x + int(i * waveform_width / points_to_show)
                    y = waveform_y + int(waveform_height * (1.0 - norm_val * 0.8 - 0.1)) # 10% padding
                    
                    if 0 <= x < waveform_x + waveform_width and waveform_y <= y < waveform_y + waveform_height:
                        points.append((x, y))
                
                if len(points) > 1:
                    cv2.polylines(dashboard, [np.array(points)], False, (0, 200, 255), 2)
            else:
                # No pulse detected - render flat horizontal line at center
                center_y = waveform_y + waveform_height // 2
                cv2.line(dashboard, (waveform_x, center_y), (waveform_x + waveform_width, center_y), 
                        self.COLOR_DARK_GREY, 2)
                        
        return dashboard

    def combine_frame_and_dashboard(self, frame, dashboard):
        """Combine camera frame and dashboard side-by-side"""
        return np.hstack([frame, dashboard])

    def draw_xray_sweep(self, frame, wireframe_layer, face_rect=None, face_mask=None):
        """
        Draws an 'X-Ray' Scan Effect.
        1. Draws the 'Wireframe' ONLY where the 'Scan Bar' is passing AND inside the face oval.
        2. Draws the 'Scan Bar' itself (gradient) masked to face oval.
        """
        if face_rect is None or wireframe_layer is None:
            return frame
            
        import time
        x, y, w, h = face_rect
        
        t = time.time()
        loop_time = 2.0 # User requested 2.0s
        progress = (t % loop_time) / loop_time
        
        scan_x = int(x + (w * progress))
        
        h_frame, w_frame, _ = frame.shape
        
        # --- 1. Create the Scan Bar Mask ---
        # "Width = 1/4th of face bounding box"
        bar_width = int(w * 0.25)
        if bar_width < 10: bar_width = 10
        
        # Create gradient mask for the bar
        mask_bar = np.zeros((h_frame, w_frame), dtype=np.float32)
        
        roi_x1 = max(0, scan_x - bar_width)
        roi_x2 = min(w_frame, scan_x + 10)
        roi_y1 = max(0, y)
        roi_y2 = min(h_frame, y + h)
        
        if roi_x2 > roi_x1 and roi_y2 > roi_y1:
            xs = np.arange(roi_x1, roi_x2)
            intensities = 1.0 - (scan_x - xs) / bar_width
            intensities = np.clip(intensities, 0.0, 1.0)
            roi_h = roi_y2 - roi_y1
            grad_roi = np.tile(intensities, (roi_h, 1))
            mask_bar[roi_y1:roi_y2, roi_x1:roi_x2] = grad_roi
            
        # --- 2. Apply Face Oval Stencil ---
        # "Use a bitwise Alpha-Mask"
        # If face_mask provided, intersect with it
        final_mask = mask_bar
        if face_mask is not None:
             # Normalize face_mask to 0.0-1.0
             face_mask_norm = face_mask.astype(np.float32) / 255.0
             
             # Strict masking: Ensure anything outside face_mask is exactly 0
             final_mask = mask_bar * face_mask_norm
             
             # Double-check: Force 0 where face_mask is 0
             # (Redundant but ensures "Box" issue is killed)
             final_mask[face_mask == 0] = 0.0
             
        # --- 3. Composite Wireframe ---
        mask_3c = cv2.merge([final_mask, final_mask, final_mask])
        
        # Multiply wireframe by mask
        wireframe_revealed = (wireframe_layer.astype(np.float32) * mask_3c).astype(np.uint8)
        
        # Add to frame (Additive blend)
        frame = cv2.add(frame, wireframe_revealed)
        
        # --- 4. Draw the Scan Bar Visuals (Masked) ---
        # Faint cyan glow only within the face oval
        cyan_color = (255, 255, 0) # Cyan BGR
        cyan_layer = np.full_like(frame, cyan_color)
        
        # Faint glow: 15% max opacity
        glow_mask = mask_3c * 0.15
        
        glow_layer = (cyan_layer.astype(np.float32) * glow_mask).astype(np.uint8)
        frame = cv2.add(frame, glow_layer)
        
        # Draw a thin leading line (clipped to face mask if possible, else rect)
        # To clip line to face mask, we can just draw it on a temp layer and mask it
        line_layer = np.zeros_like(frame)
        cv2.line(line_layer, (scan_x, roi_y1), (scan_x, roi_y2), (200, 255, 200), 1)
        
        if face_mask is not None:
            line_layer = cv2.bitwise_and(line_layer, line_layer, mask=face_mask)
            
        frame = cv2.add(frame, line_layer)
        
        return frame
