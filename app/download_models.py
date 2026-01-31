import os
import urllib.request
import ssl

def download_models():
    # Define the base directory (parent of app directory)
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    models_dir = os.path.join(base_dir, "models")
    
    # Create models directory if it doesn't exist
    if not os.path.exists(models_dir):
        print(f"Creating directory: {models_dir}")
        os.makedirs(models_dir)
    
    # Files to download
    files = [
        {
            "url": "https://raw.githubusercontent.com/opencv/opencv_3rdparty/dnn_samples_face_detector_20170830/res10_300x300_ssd_iter_140000.caffemodel",
            "filename": "res10_300x300_ssd_iter_140000.caffemodel"
        },
        {
            "url": "https://raw.githubusercontent.com/opencv/opencv/master/samples/dnn/face_detector/deploy.prototxt",
            "filename": "deploy.prototxt"
        }
    ]
    
    # Create an unverified context to avoid SSL errors with some setups
    ssl_context = ssl._create_unverified_context()
    
    print(f"Downloading models to: {models_dir}")
    
    for item in files:
        url = item["url"]
        filename = item["filename"]
        filepath = os.path.join(models_dir, filename)
        
        if os.path.exists(filepath):
            print(f"File already exists: {filename}")
            continue
            
        print(f"Downloading {filename}...")
        try:
            # Open the URL and read content
            with urllib.request.urlopen(url, context=ssl_context) as response:
                content = response.read()
                
            # Write content to file
            with open(filepath, 'wb') as f:
                f.write(content)
                
            print(f"Successfully downloaded: {filename}")
        except Exception as e:
            print(f"Failed to download {filename}: {e}")

if __name__ == "__main__":
    download_models()
