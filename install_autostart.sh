#!/bin/bash
set -e

echo "=== CÀI ĐẶT TỰ ĐỘNG CHẠY SMART LAB KHI BẬT NGUỒN RASPBERRY PI ==="

# Dừng tiến trình chạy tay nếu có để tránh xung đột GPIO và cổng 5000
pkill -f /home/generic/labs/CK/lab_manager.py 2>/dev/null || true

sudo cp /home/generic/labs/CK/smartlab.service /etc/systemd/system/smartlab.service
sudo systemctl daemon-reload
sudo systemctl enable smartlab.service
sudo systemctl restart smartlab.service

echo ""
echo "=== HOÀN TẤT! TRẠNG THÁI DỊCH VỤ ==="
sudo systemctl status smartlab.service --no-pager

