import os
import sys
import uuid
import datetime
from flask import Flask, render_template, request, jsonify, send_from_directory
import cv2
import numpy as np
from werkzeug.utils import secure_filename

# Thêm thư mục gốc vào sys.path để import module biomni
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from biomni.tool.pathology import analyze_aortic_diameter_and_geometry

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
app.config['RESULTS_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results')
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'dcm', 'dicom'}

# Tạo thư mục nếu chưa tồn tại
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['RESULTS_FOLDER'], exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'Không tìm thấy file'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'error': 'Không có file nào được chọn'}), 400
    
    if file and allowed_file(file.filename):
        # Tạo tên file an toàn và duy nhất
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4().hex}_{filename}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(file_path)
        
        # Tạo thư mục kết quả riêng cho file này
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        result_folder = os.path.join(app.config['RESULTS_FOLDER'], f"{timestamp}_{os.path.splitext(unique_filename)[0]}")
        os.makedirs(result_folder, exist_ok=True)
        
        try:
            # Phân tích hình ảnh tim mạch
            results = analyze_aortic_diameter_and_geometry(file_path, result_folder)
            
            # Lấy đường dẫn đến file kết quả
            result_image = None
            result_text = None
            
            for file in os.listdir(result_folder):
                if file.endswith('.png'):
                    result_image = f"/results/{os.path.basename(result_folder)}/{file}"
                elif file.endswith('.txt'):
                    result_text = f"/results/{os.path.basename(result_folder)}/{file}"
                    
                    # Đọc nội dung file kết quả
                    with open(os.path.join(result_folder, file), 'r') as f:
                        measurements = {}
                        for line in f:
                            if ':' in line:
                                key, value = line.strip().split(':', 1)
                                measurements[key.strip()] = value.strip()
            
            return jsonify({
                'success': True,
                'message': 'Phân tích thành công',
                'result_image': result_image,
                'result_text': result_text,
                'measurements': measurements
            })
            
        except Exception as e:
            return jsonify({'error': f'Lỗi khi phân tích hình ảnh: {str(e)}'}), 500
    
    return jsonify({'error': 'Định dạng file không được hỗ trợ'}), 400

@app.route('/results/<path:filename>')
def results(filename):
    return send_from_directory(app.config['RESULTS_FOLDER'], filename)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8080)