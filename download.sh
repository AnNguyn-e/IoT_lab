source .env/bin/activate
pip install paho-mqtt
sudo apt update
sudo apt install -y python3-lgpio liblgpio-dev
# Kích hoạt môi trường ảo của bạn
source /home/generic/labs/CK/.env/bin/activate

# Cài đặt gói tương thích lgpio cho môi trường ảo
pip install rpi-lgpio
python /home/generic/labs/CK/send_telemetry.py