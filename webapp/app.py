import os
import sys
import uuid
import datetime
import traceback
import json
import re
from flask import Flask, render_template, request, jsonify, send_from_directory
import cv2
import numpy as np
from werkzeug.utils import secure_filename

# Thêm thư mục gốc vào sys.path để import module biomni
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from biomni.tool.pathology import analyze_aortic_diameter_and_geometry, analyze_bone_microct_morphometry
from biomni.tool.immunology import analyze_immunohistochemistry_image

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
app.config['RESULTS_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results')
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'dcm', 'dicom', 'tif', 'tiff'}

# Tạo thư mục nếu chưa tồn tại
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['RESULTS_FOLDER'], exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/results/<path:filename>')
def serve_results(filename):
    return send_from_directory(app.config['RESULTS_FOLDER'], filename)

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'Không tìm thấy file'}), 400
    
    file = request.files['file']
    analysis_type = request.form.get('analysis_type', 'cardiac')
    
    if file.filename == '':
        return jsonify({'error': 'Không có file nào được chọn'}), 400
    
    if file and allowed_file(file.filename):
        try:
            # Tạo tên file an toàn và duy nhất
            # Xử lý tên file để loại bỏ ký tự đặc biệt và Unicode
            original_filename = file.filename
            if original_filename.startswith('\ufeff'):
                original_filename = original_filename[1:]  # Loại bỏ BOM Unicode nếu có
            ascii_filename = re.sub(r'[^\x00-\x7F]+', '_', original_filename)
            filename = secure_filename(ascii_filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            file.save(file_path)
            
            # Tạo thư mục kết quả riêng cho file này
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            result_folder = os.path.join(app.config['RESULTS_FOLDER'], f"{timestamp}_{os.path.splitext(unique_filename)[0]}")
            os.makedirs(result_folder, exist_ok=True)
        except Exception as e:
            print(f"Lỗi khi xử lý tệp tin: {str(e)}")
            return jsonify({'error': f'Lỗi khi xử lý tệp tin: {str(e)}'}), 500
        
        try:
            # Phân tích hình ảnh dựa trên loại phân tích được chọn
            measurements = {}
            result_image = None
            result_text = None
            
            # Tạo file log để ghi lại lỗi
            log_file = os.path.join(result_folder, "error_log.txt")
            
            if analysis_type == 'cardiac':
                # Phân tích hình ảnh tim mạch
                try:
                    results = analyze_aortic_diameter_and_geometry(file_path, result_folder)
                    analysis_name = "Phân tích hình ảnh tim mạch"
                except Exception as e:
                    with open(log_file, 'w') as f:
                        f.write(f"Lỗi phân tích hình ảnh tim mạch: {str(e)}")
                    return jsonify({'error': f'Lỗi phân tích hình ảnh tim mạch: {str(e)}'}), 500
            elif analysis_type == 'bone':
                # Phân tích hình ảnh xương
                try:
                    # Kiểm tra định dạng file
                    file_ext = os.path.splitext(file_path)[1].lower()
                    if file_ext not in ['.tif', '.tiff', '.png', '.jpg', '.jpeg']:
                        error_msg = f"Định dạng file không hỗ trợ cho phân tích xương. Hỗ trợ: .tif, .tiff, .png, .jpg, .jpeg"
                        with open(log_file, 'w') as f:
                            f.write(error_msg)
                        return jsonify({'error': error_msg, 'show_error': True}), 400
                    
                    # In thông tin debug
                    print(f"Đang phân tích hình ảnh xương: {file_path}")
                    print(f"Thư mục kết quả: {result_folder}")
                    
                    # Tạo thư mục kết quả nếu chưa tồn tại
                    os.makedirs(result_folder, exist_ok=True)
                    
                    results = analyze_bone_microct_morphometry(file_path, result_folder)
                    analysis_name = "Phân tích hình ảnh xương"
                    
                    # In kết quả để debug
                    print(f"Kết quả phân tích: {results}")
                    
                    # Đọc file kết quả JSON để hiển thị lên webapp
                    json_result_path = os.path.join(result_folder, "bone_morphometry_results.json")
                    if os.path.exists(json_result_path):
                        with open(json_result_path, 'r') as f:
                            bone_measurements = json.load(f)
                            
                        # Định dạng lại các giá trị để hiển thị đẹp hơn
                        measurements = {
                            "Mật độ khoáng xương (BMD)": f"{bone_measurements['BMD']:.2f} đơn vị",
                            "Thể tích xương (BV)": f"{bone_measurements['BV']} voxel",
                            "Tỷ lệ BV/TV": f"{bone_measurements['BV/TV']:.4f}",
                            "Độ dày bè xương (Tb.Th)": f"{bone_measurements['Tb.Th']:.2f} voxel",
                            "Khoảng cách giữa các bè xương (Tb.S)": f"{bone_measurements['Tb.S']:.2f} voxel",
                            "Số lượng bè xương (Tb.N)": f"{bone_measurements['Tb.N']:.4f} 1/voxel"
                        }
                    
                    # Không tìm hình ảnh kết quả ở đây, để xử lý chung ở phần sau
                except Exception as e:
                    error_detail = traceback.format_exc()
                    print(f"LỖI: {str(e)}")
                    print(f"Chi tiết lỗi: {error_detail}")
                    
                    with open(log_file, 'w') as f:
                        f.write(f"Lỗi phân tích hình ảnh xương: {str(e)}\nStack trace: {error_detail}")
                    
                    return jsonify({
                        'error': f'Lỗi phân tích hình ảnh xương: {str(e)}', 
                        'error_detail': error_detail,
                        'show_error': True
                    }), 500
            elif analysis_type == 'immunohisto':
                # Phân tích hình ảnh miễn dịch
                try:
                    protein_name = request.form.get('protein_name', 'Unknown')
                    results = analyze_immunohistochemistry_image(file_path, protein_name, result_folder)
                    analysis_name = "Phân tích hình ảnh miễn dịch"
                except Exception as e:
                    with open(log_file, 'w') as f:
                        f.write(f"Lỗi phân tích hình ảnh miễn dịch: {str(e)}")
                    return jsonify({'error': f'Lỗi phân tích hình ảnh miễn dịch: {str(e)}'}), 500
            else:
                return jsonify({'error': 'Loại phân tích không hợp lệ'}), 400
            
            # Lấy đường dẫn đến file kết quả
            result_image = None
            result_text = None
            
            print(f"Đang tìm hình ảnh trong thư mục: {result_folder}")
            print(f"Các tệp tin trong thư mục kết quả: {os.listdir(result_folder) if os.path.exists(result_folder) else 'Thư mục không tồn tại'}")
            
            # Tìm tất cả các file trong thư mục kết quả
            if os.path.exists(result_folder):
                for file in os.listdir(result_folder):
                    file_path = os.path.join(result_folder, file)
                    print(f"Kiểm tra file: {file_path}")
                    
                    # Tìm file hình ảnh
                    if file.lower().endswith(('.png', '.jpg', '.jpeg', '.tif', '.tiff')):
                        # Sử dụng đường dẫn tương đối cho hình ảnh kết quả
                        result_image = f"results/{os.path.basename(result_folder)}/{file}"
                        print(f"Đã tìm thấy hình ảnh kết quả: {file_path}, URL: {result_image}")
                    
                    # Tìm file văn bản
                    elif file.endswith('.txt'):
                        result_text = f"results/{os.path.basename(result_folder)}/{file}"
                        
                        # Đọc nội dung file kết quả
                        try:
                            with open(file_path, 'r') as f:
                                content = f.read()
                                # Trích xuất các phép đo từ nội dung
                                for line in content.split('\n'):
                                    if ':' in line:
                                        key, value = line.strip().split(':', 1)
                                        measurements[key.strip()] = value.strip()
                        except Exception as e:
                            print(f"Lỗi khi đọc file văn bản: {str(e)}")
                    
                    # Tìm file CSV (đặc biệt cho phân tích miễn dịch)
                    elif file.endswith('.csv') and analysis_type == 'immunohisto':
                        try:
                            import csv
                            with open(file_path, 'r') as f:
                                reader = csv.reader(f)
                                header = next(reader)  # Đọc header
                                data = list(reader)
                                if data:
                                    measurements['Số vùng phân tích'] = str(len(data))
                                    # Tính giá trị trung bình của cường độ
                                    if 'Mean Intensity' in header:
                                        intensity_idx = header.index('Mean Intensity')
                                        avg_intensity = sum(float(row[intensity_idx]) for row in data) / len(data)
                                        measurements['Cường độ trung bình'] = f"{avg_intensity:.2f}"
                        except Exception as e:
                            print(f"Lỗi khi đọc file CSV: {str(e)}")
            
            # Nếu là phân tích xương và có file JSON kết quả, sử dụng kết quả từ JSON
            if analysis_type == 'bone' and 'measurements' in locals() and isinstance(measurements, dict):
                # Đảm bảo chỉ hiển thị kết quả phân tích xương
                if "Aortic Root Diameter" in measurements:
                    measurements = {}
            
            return jsonify({
                'success': True,
                'message': f'{analysis_name} thành công',
                'result_image': result_image,
                'result_text': result_text,
                'measurements': measurements,
                'analysis_type': analysis_type
            })
            
        except Exception as e:
            return jsonify({'error': f'Lỗi khi phân tích hình ảnh: {str(e)}'}), 500
    
    return jsonify({'error': 'Định dạng file không được hỗ trợ'}), 400

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8080)