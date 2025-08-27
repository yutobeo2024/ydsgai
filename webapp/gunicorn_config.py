import multiprocessing

# Số worker cho Gunicorn
workers = multiprocessing.cpu_count() * 2 + 1
# Số thread cho mỗi worker
threads = 2
# Địa chỉ và cổng để Gunicorn lắng nghe
bind = "127.0.0.1:8000"
# Thời gian timeout cho worker
timeout = 120
# Tắt chế độ debug
reload = False
# Đường dẫn đến file log
accesslog = "/var/log/biomni/access.log"
errorlog = "/var/log/biomni/error.log"
# Cấp độ log
loglevel = "info"