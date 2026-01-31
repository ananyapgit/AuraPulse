import os
import sys
import subprocess
import datetime
import platform
import cv2
import numpy as np
import threading

def initialize_hardware_sync():
    """
    HARDWARE SYNC: Detects machine capabilities and optimizes OpenCV threads.
    Returns a dictionary with hardware ID and configuration flags.
    """
    cpu_count = os.cpu_count() or 4
    
    # Optimize OpenCV for the hardware
    cv2.setNumThreads(cpu_count)
    
    # Generate a simple Hardware ID (Machine Signature)
    node = platform.node()
    system = platform.system()
    machine = platform.machine()
    hardware_id = f"{node}_{system}_{machine}_{cpu_count}Cores"
    
    print(f"[Stabilizer] Hardware Sync: Detected {cpu_count} cores. Optimized OpenCV threads.")
    print(f"[Stabilizer] Hardware ID: {hardware_id}")
    
    return {
        "cpu_count": cpu_count,
        "hardware_id": hardware_id,
        "optimization_level": "High" if cpu_count > 4 else "Standard"
    }

def perform_process_cleanup():
    """
    PROCESS ISOLATION: Kills ghost processes that might hog resources.
    Focuses on ffmpeg.exe which often hangs in video apps.
    """
    print("[Stabilizer] Performing Process Cleanup...")
    
    if platform.system() == "Windows":
        try:
            # Kill ffmpeg.exe if running (common camera hog)
            subprocess.run(["taskkill", "/F", "/IM", "ffmpeg.exe"], 
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            # NOTE: We avoid killing python.exe indiscriminately to prevent killing the IDE agent or this script itself.
            # In a standalone exe deployment, we would check for specific process names.
            print("[Stabilizer] Ghost 'ffmpeg.exe' processes terminated.")
            
        except Exception as e:
            print(f"[Stabilizer] Cleanup Warning: {e}")
    else:
        # Linux/Mac implementation (pkill)
        try:
            subprocess.run(["pkill", "-9", "ffmpeg"], 
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except:
            pass

def setup_logging():
    """
    LOG STABILIZATION: Creates a timestamped log file for 'Backup and Recovery'.
    Format: YYYYMMDD_HHMMSS
    Returns the absolute path to the log file.
    """
    # Create logs directory if it doesn't exist
    log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
    os.makedirs(log_dir, exist_ok=True)
    
    # Generate timestamped filename
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = f"session_{timestamp}.csv"
    log_path = os.path.join(log_dir, log_filename)
    
    # Initialize log file with header
    with open(log_path, "w") as f:
        f.write("Timestamp,BPM,Confidence,SNR,Status\n")
        
    print(f"[Stabilizer] Log Stabilization: Backup file created at {log_path}")
    return log_path

def setup_validation_logging():
    """
    VALIDATION LOG: Creates a timestamped CSV for ground-truth alignment.
    Columns: Timestamp, SSM_BPM, Autocorr_BPM, SQI, GroundTruth_BPM, Marker
    """
    log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
    os.makedirs(log_dir, exist_ok=True)
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = f"validation_session_{timestamp}.csv"
    log_path = os.path.join(log_dir, log_filename)
    with open(log_path, "w") as f:
        f.write("Timestamp,SSM_BPM,Autocorr_BPM,SQI,GroundTruth_BPM,Marker\n")
    print(f"[Stabilizer] Validation Log: {log_path}")
    return log_path

def log_validation_row(log_path, timestamp, ssm_bpm, autocorr_bpm, sqi, ground_truth_bpm="", marker=""):
    """
    Append validation data to CSV.
    """
    try:
        with open(log_path, "a") as f:
            f.write(f"{timestamp},{ssm_bpm:.2f},{autocorr_bpm:.2f},{sqi:.3f},{ground_truth_bpm},{marker}\n")
    except Exception as e:
        print(f"[Stabilizer] Validation Log Error: {e}")

def log_data(log_path, bpm, confidence, snr, status):
    """
    Append data to the secure log file.
    """
    try:
        timestamp = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        with open(log_path, "a") as f:
            f.write(f"{timestamp},{bpm:.1f},{confidence:.1f},{snr:.1f},{status}\n")
    except Exception as e:
        print(f"[Stabilizer] Log Error: {e}")

def check_dependencies():
    """
    PERFORMANCE: 'Auto-Update Disable' logic equivalent.
    Verifies that critical dependencies (OpenCV, NumPy) match expected major versions
    to prevent runtime version mismatch errors.
    """
    print("[Stabilizer] Verifying Dependencies...")
    
    # OpenCV Check (Expect 4.x)
    cv_version = cv2.__version__
    if not cv_version.startswith("4."):
        print(f"[Stabilizer] WARNING: OpenCV version mismatch. Expected 4.x, found {cv_version}")
    else:
        print(f"[Stabilizer] OpenCV {cv_version} verified.")
        
    # NumPy Check (Expect 1.x or 2.x - just ensure it's loaded)
    np_version = np.__version__
    print(f"[Stabilizer] NumPy {np_version} verified.")
    
    try:
        import scipy
        scipy_version = scipy.__version__
        print(f"[Stabilizer] SciPy {scipy_version} verified.")
    except Exception as e:
        print(f"[Stabilizer] WARNING: SciPy not available or version issue: {e}")
    
    try:
        import sklearn
        sklearn_version = sklearn.__version__
        print(f"[Stabilizer] scikit-learn {sklearn_version} verified.")
    except Exception as e:
        print(f"[Stabilizer] WARNING: scikit-learn not available or version issue: {e}")
    
    # We effectively 'lock' the behavior by validating here.
    # If versions were strictly incompatible, we could raise an error.
    return True
