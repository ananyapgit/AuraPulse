import cv2
import numpy as np
import mediapipe as mp

# Initialize MediaPipe FaceMesh
mp_face_mesh = mp.solutions.face_mesh
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

face_mesh = mp_face_mesh.FaceMesh(
    static_image_mode=False,
    max_num_faces=2, # Allow detection of multiple faces for "Single User" enforcement
    refine_landmarks=True,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
)

# --- PHUSE LAB ROI STANDARDS ---
# HOLISTIC FACE MASK (Forehead + Cheeks)
# Forehead: 10, 151, 67, 297
# Cheeks: 117, 346, 50, 280
FOREHEAD_IDX = [10, 151, 67, 297]
CHEEKS_IDX = [117, 346, 50, 280]
# Full-Face Bitwise Mask Indices
HOLISTIC_ROI_IDX = FOREHEAD_IDX + CHEEKS_IDX

# --- EXCLUSION ZONES (Eyes, Mouth, Eyebrows) ---
LEFT_EYE_IDX = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
RIGHT_EYE_IDX = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]
LIPS_IDX = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
LEFT_EYEBROW_IDX = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
RIGHT_EYEBROW_IDX = [336, 296, 334, 293, 300, 276, 283, 282, 295, 285]

def get_landmarks(frame):
    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = face_mesh.process(frame_rgb)
    if results.multi_face_landmarks:
        # Return all faces for counting
        return results.multi_face_landmarks
    return None

def _landmarks_to_points(landmarks, idx_list, w, h):
    points = []
    for i in idx_list:
        lm = landmarks.landmark[i]
        points.append((int(lm.x * w), int(lm.y * h)))
    return np.array(points, dtype=np.int32)

def draw_dynamic_wireframe(frame, landmarks):
    """
    Returns a layer containing the cyan FACEMESH_TESSELATION on a black background.
    Does NOT blend with frame.
    """
    h, w, _ = frame.shape
    wireframe_layer = np.zeros((h, w, 3), dtype=np.uint8)
    
    if landmarks:
        # Cyan color (BGR: 255, 255, 0)
        cyan_spec = mp_drawing.DrawingSpec(color=(255, 255, 0), thickness=1, circle_radius=1)
        
        mp_drawing.draw_landmarks(
            image=wireframe_layer,
            landmark_list=landmarks,
            connections=mp_face_mesh.FACEMESH_TESSELATION,
            landmark_drawing_spec=None,
            connection_drawing_spec=cyan_spec
        )
    return wireframe_layer

def _get_skin_mask(frame):
    """
    Generates a skin color mask using pyVHR standard YCrCb thresholds.
    Y > 80, 77 < Cb < 127, 133 < Cr < 173
    """
    img_ycrcb = cv2.cvtColor(frame, cv2.COLOR_BGR2YCrCb)
    
    # Define ranges (Y, Cr, Cb)
    # Note: OpenCV YCrCb order is Y, Cr, Cb
    # pyVHR: Cr in [133, 173], Cb in [77, 127]
    
    lower = np.array([80, 133, 77], dtype=np.uint8)
    upper = np.array([255, 173, 127], dtype=np.uint8)
    
    skin_mask = cv2.inRange(img_ycrcb, lower, upper)
    return skin_mask

def extract_skin_signal(frame, landmarks):
    """
    Segments skin using:
    1. ZERO-CONTAMINATION 'BLACKOUT' MASK (Forehead + Cheeks).
    2. pyVHR SKIN COLOR FILTER (YCrCb).
    
    Returns averaged RGB from valid skin pixels.
    """
    h, w, _ = frame.shape
    
    # 1. Base Mask: Blackout Zone (Landmarks)
    mask_poly = np.zeros((h, w), dtype=np.uint8)
    
    # HOLISTIC FACE MASK (Forehead + Cheeks)
    # Uses the convex hull of the union of all ROI points to create a "Face Oval"
    # This maximizes Spatial Mass while excluding background.
    all_roi_points = _landmarks_to_points(landmarks, HOLISTIC_ROI_IDX, w, h)
    cv2.fillPoly(mask_poly, [cv2.convexHull(all_roi_points)], 255)
    
    # Exclude eyes/mouth explicitly
    exclusions = [LEFT_EYE_IDX, RIGHT_EYE_IDX, LIPS_IDX, LEFT_EYEBROW_IDX, RIGHT_EYEBROW_IDX]
    for idx_list in exclusions:
        ex_points = _landmarks_to_points(landmarks, idx_list, w, h)
        cv2.fillPoly(mask_poly, [ex_points], 0)
    
    # 2. Skin Color Filter (pyVHR standard)
    mask_color = _get_skin_mask(frame)
    
    # 3. Intersection & Ghost Blackout
    # Force all pixels OUTSIDE the mask to [0, 0, 0] (Visual & Math purity)
    mask_final = cv2.bitwise_and(mask_poly, mask_color)
    
    if cv2.countNonZero(mask_final) < 100:
        return None, None
        
    # Apply "Ghost Blackout" - although cv2.mean uses the mask, 
    # we explicitly enforce the blackout on a copy for rigorous signal extraction logic if needed,
    # or just rely on the mean calculation which is mathematically equivalent.
    # However, for "Spatial Mass" maximization in the user's mental model, 
    # we ensure the source pixels are conceptually isolated.
    # We will return the mean, which is what matters.
    
    mean_val = cv2.mean(frame, mask=mask_final) # (B, G, R, A)
    
    # Return (R, G, B), mask
    return (mean_val[2], mean_val[1], mean_val[0]), mask_final

def extract_background_roi(frame, landmarks):
    """
    Extracts a 20x20 pixel area of the BACKGROUND (non-skin) for APON.
    Finds the corner furthest from the face center.
    Returns: (mean_r, mean_g, mean_b)
    """
    h, w, _ = frame.shape
    
    # Calculate face center
    xs = [lm.x for lm in landmarks.landmark]
    ys = [lm.y for lm in landmarks.landmark]
    cx = int((min(xs) + max(xs)) / 2.0 * w)
    cy = int((min(ys) + max(ys)) / 2.0 * h)
    
    # Define 4 corners (20x20)
    corners = [
        (0, 0, 20, 20),           # Top-Left
        (w-20, 0, w, 20),         # Top-Right
        (0, h-20, 20, h),         # Bottom-Left
        (w-20, h-20, w, h)        # Bottom-Right
    ]
    
    best_roi = None
    max_dist = -1
    
    for (x1, y1, x2, y2) in corners:
        # Center of ROI
        rcx = (x1 + x2) / 2
        rcy = (y1 + y2) / 2
        
        dist = (rcx - cx)**2 + (rcy - cy)**2
        if dist > max_dist:
            max_dist = dist
            best_roi = frame[y1:y2, x1:x2]
            
    if best_roi is None:
        # Fallback
        best_roi = frame[0:20, 0:20]
        
    mean_val = cv2.mean(best_roi) # (B, G, R, A)
    return (mean_val[2], mean_val[1], mean_val[0])

def extract_roi_grid(frame, landmarks):
    """
    Divides the face bounding box into a 10x10 grid.
    Returns a list of 100 tuples (r, g, b, valid_fraction).
    """
    h_frame, w_frame, _ = frame.shape
    
    # Get bounding box of landmarks
    xs = [lm.x for lm in landmarks.landmark]
    ys = [lm.y for lm in landmarks.landmark]
    
    x_min = int(min(xs) * w_frame)
    x_max = int(max(xs) * w_frame)
    y_min = int(min(ys) * h_frame)
    y_max = int(max(ys) * h_frame)
    
    # Clamp
    x_min = max(0, x_min)
    y_min = max(0, y_min)
    x_max = min(w_frame, x_max)
    y_max = min(h_frame, y_max)
    
    w_box = x_max - x_min
    h_box = y_max - y_min
    
    if w_box < 10 or h_box < 10:
        return []
        
    # Cell size
    cell_w = w_box / 10.0
    cell_h = h_box / 10.0
    
    grid_data = []
    
    # Create face mask for validation
    # Use Blackout Mask for strict Zero-Contamination
    mask_full = np.zeros((h_frame, w_frame), dtype=np.uint8)
    # Re-use the same holistic mask logic
    all_roi_points = _landmarks_to_points(landmarks, FOREHEAD_IDX + CHEEKS_IDX, w_frame, h_frame)
    cv2.fillPoly(mask_full, [cv2.convexHull(all_roi_points)], 255)
    
    # Exclusions
    exclusions = [LEFT_EYE_IDX, RIGHT_EYE_IDX, LIPS_IDX, LEFT_EYEBROW_IDX, RIGHT_EYEBROW_IDX]
    for idx_list in exclusions:
        ex_points = _landmarks_to_points(landmarks, idx_list, w_frame, h_frame)
        cv2.fillPoly(mask_full, [ex_points], 0)
        
    # Skin Color Filter (Standardization)
    mask_color = _get_skin_mask(frame)
    mask_full = cv2.bitwise_and(mask_full, mask_color)
    
    for row in range(10):
        for col in range(10):
            # Define cell rect
            c_x1 = int(x_min + col * cell_w)
            c_y1 = int(y_min + row * cell_h)
            c_x2 = int(x_min + (col + 1) * cell_w)
            c_y2 = int(y_min + (row + 1) * cell_h)
            
            # Clip
            c_x1 = max(0, c_x1); c_y1 = max(0, c_y1)
            c_x2 = min(w_frame, c_x2); c_y2 = min(h_frame, c_y2)
            
            if c_x2 <= c_x1 or c_y2 <= c_y1:
                grid_data.append((0,0,0,0))
                continue
                
            # Create cell mask
            cell_mask = np.zeros((h_frame, w_frame), dtype=np.uint8)
            cv2.rectangle(cell_mask, (c_x1, c_y1), (c_x2, c_y2), 255, -1)
            
            # Intersection with face
            intersection = cv2.bitwise_and(mask_full, cell_mask)
            valid_pixels = cv2.countNonZero(intersection)
            total_pixels = (c_x2 - c_x1) * (c_y2 - c_y1)
            
            if valid_pixels > 0:
                mean_val = cv2.mean(frame, mask=intersection) # BGR
                valid_fraction = valid_pixels / (total_pixels + 1e-6)
                grid_data.append((mean_val[2], mean_val[1], mean_val[0], valid_fraction))
            else:
                grid_data.append((0,0,0,0))
                
    return grid_data
