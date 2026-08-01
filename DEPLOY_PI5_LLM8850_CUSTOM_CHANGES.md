# Triển khai bản Whisplay tùy chỉnh lên Pi 5 dùng image LLM8850

Tài liệu này áp dụng cho trường hợp:

- Raspberry Pi 5 đã được flash image LLM8850 theo [wiki PiSugar](https://github.com/PiSugar/whisplay-ai-chatbot/wiki/Prebuild-Image-%E2%80%90-LLM8850).
- Mã nguồn mới nằm trên máy Windows tại:
  - `C:\chatbot\Whisplay`
  - `C:\chatbot\whisplay-ai-chatbot`
- Hai repo tùy chỉnh đang dùng các remote:
  - `https://github.com/k07121996/Whisplay-rev.git`, nhánh `main`
  - `https://github.com/k07121996/whisplay-ai-chatbot-rev.git`, nhánh `master`

Image LLM8850 gốc chứa `whisplay-ai-chatbot` v1.2.1 tại `/home/pi/whisplay-ai-chatbot` và khởi động bằng `chatbot.service`. Code mới hỗ trợ kiến trúc `whisplay-daemon`: daemon sở hữu LCD, nút, LED và framebuffer; chatbot đăng ký như một ứng dụng foreground. Không chạy đồng thời daemon và chatbot legacy vì có thể tranh chấp phần cứng, ASR/TTS hoặc cổng dịch vụ.

## Tổng quan quy trình khuyến nghị

1. Commit và push hai repo từ Windows.
2. SSH vào Pi, kiểm tra image và sao lưu cấu hình hiện tại.
3. Cập nhật/cài `Whisplay` và `whisplay-daemon`.
4. Cập nhật chatbot nhưng giữ nguyên `.env`, dữ liệu và các thành phần LLM8850.
5. Build chatbot, đăng ký với daemon và chạy thử.
6. Chỉ cài lại kernel/audio driver nếu thay đổi của bạn thực sự liên quan driver.

## 1. Chuẩn bị trên Windows

Mở PowerShell:

```powershell
git -C C:\chatbot\Whisplay status
git -C C:\chatbot\whisplay-ai-chatbot status
```

Chỉ commit những file bạn muốn triển khai. Sau đó push đúng nhánh:

```powershell
git -C C:\chatbot\Whisplay push origin main
git -C C:\chatbot\whisplay-ai-chatbot push origin master
```

Xác nhận commit sẽ triển khai:

```powershell
git -C C:\chatbot\Whisplay log -1 --oneline
git -C C:\chatbot\whisplay-ai-chatbot log -1 --oneline
```

Ghi lại hai commit ID để đối chiếu trên Pi.

## 2. SSH vào Pi và kiểm tra hiện trạng

Theo image mặc định:

```bash
ssh pi@<PI_IP>
```

Kiểm tra dung lượng, phiên bản và service:

```bash
df -h /
uname -a
node -v
python3 --version
systemctl is-active chatbot.service || true
systemctl is-active whisplay-daemon.service || true
systemctl cat chatbot.service 2>/dev/null || true
systemctl cat whisplay-daemon.service 2>/dev/null || true
```

Image có thể chưa tự mở rộng phân vùng. Nếu `/` vẫn nhỏ hơn dung lượng thật của thẻ:

```bash
sudo raspi-config --expand-rootfs
sudo reboot
```

SSH lại sau khi Pi khởi động.

## 3. Sao lưu trước khi triển khai

Tạo thư mục backup có timestamp:

```bash
DEPLOY_TAG="$(date +%Y%m%d-%H%M%S)"
BACKUP_DIR="$HOME/whisplay-backup-$DEPLOY_TAG"
mkdir -p "$BACKUP_DIR"
printf 'export DEPLOY_TAG=%q\nexport BACKUP_DIR=%q\n' \
  "$DEPLOY_TAG" "$BACKUP_DIR" > "$HOME/.whisplay-deploy-vars"
echo "$BACKUP_DIR"
```

Sau mỗi lần reboot hoặc mở phiên SSH mới trong quá trình triển khai, nạp lại hai biến:

```bash
source "$HOME/.whisplay-deploy-vars"
```

Sao lưu cấu hình và dữ liệu chatbot:

```bash
cd "$HOME/whisplay-ai-chatbot"
cp -a .env "$BACKUP_DIR/chatbot.env"
cp -a .env.template "$BACKUP_DIR/chatbot.env.template.old" 2>/dev/null || true
cp -a data "$BACKUP_DIR/data" 2>/dev/null || true
cp -a skills "$BACKUP_DIR/skills" 2>/dev/null || true
cp -a plugins "$BACKUP_DIR/plugins" 2>/dev/null || true
git rev-parse HEAD > "$BACKUP_DIR/chatbot.commit" 2>/dev/null || true
```

Sao lưu service và cấu hình phần cứng:

```bash
sudo cp -a /etc/systemd/system/chatbot.service "$BACKUP_DIR/" 2>/dev/null || true
sudo cp -a /etc/systemd/system/whisplay-daemon.service "$BACKUP_DIR/" 2>/dev/null || true
sudo cp -a /etc/asound.conf "$BACKUP_DIR/" 2>/dev/null || true
sudo cp -a /boot/firmware/config.txt "$BACKUP_DIR/boot-config.txt" 2>/dev/null || true
```

Không xóa model, driver hay runtime LLM8850. Chúng thường nằm ngoài repo chatbot và không cần cài lại khi chỉ cập nhật UI/UX hoặc state machine.

## 4. Dừng chatbot legacy

```bash
sudo systemctl stop chatbot.service 2>/dev/null || true
sudo systemctl disable chatbot.service 2>/dev/null || true
```

Kiểm tra không còn tiến trình chatbot cũ:

```bash
pgrep -af 'run_chatbot|dist/index.js|chatbot-ui.py' || true
```

Nếu vẫn còn tiến trình, xem log và dừng service đã sinh ra tiến trình đó; không dùng `kill -9` ngay từ đầu.

## 5. Cập nhật repo `Whisplay`

### Trường hợp Pi chưa có repo

```bash
cd "$HOME"
git clone --branch main https://github.com/k07121996/Whisplay-rev.git Whisplay
```

### Trường hợp Pi đã có repo

```bash
cd "$HOME/Whisplay"
git status --short
git remote -v
```

Nếu worktree sạch:

```bash
git remote set-url origin https://github.com/k07121996/Whisplay-rev.git
git fetch origin main
git switch main
git pull --ff-only origin main
```

Nếu `git pull --ff-only` thất bại, không dùng `git reset --hard`. Dùng phương án clone sạch:

```bash
cd "$HOME"
mv Whisplay "Whisplay.before-$DEPLOY_TAG"
git clone --branch main https://github.com/k07121996/Whisplay-rev.git Whisplay
```

Xác nhận commit:

```bash
git -C "$HOME/Whisplay" log -1 --oneline
```

## 6. Cài/cập nhật `whisplay-daemon`

Chạy bằng user `pi`, không chạy toàn bộ script bằng root:

```bash
cd "$HOME/Whisplay"
python3 -m pip install -r example/requirements.txt --break-system-packages
bash daemon/install_whisplay_daemon_service.sh
```

Script sẽ tạo/cập nhật:

- `/etc/systemd/system/whisplay-daemon.service`
- `~/.whisplay-daemon/settings.json`
- `~/.whisplay-daemon/app/`
- socket `/tmp/whisplay-daemon.sock`

Kiểm tra:

```bash
systemctl is-active whisplay-daemon.service
systemctl status whisplay-daemon.service --no-pager
test -S /tmp/whisplay-daemon.sock && echo "daemon socket OK"
journalctl -u whisplay-daemon.service -n 80 --no-pager
```

### Có cần cài lại Whisplay audio/kernel driver không?

Không cần nếu thay đổi chỉ nằm trong daemon, desktop, app manager, framebuffer hoặc UI. Image LLM8850 đã có Whisplay HAT driver.

Chỉ thực hiện bước sau nếu bạn đã sửa nội dung trong `Whisplay/audio/`, driver hiện tại không nhận card, hoặc muốn chủ động nâng driver:

```bash
cd "$HOME/Whisplay"
sudo bash install_driver.sh
sudo reboot
```

Sau reboot:

```bash
aplay -l | grep -i whisplay
arecord -l | grep -i whisplay
amixer -c whisplaysound cget name='speaker'
amixer -c whisplaysound cget name='mic'
```

Việc cài kernel/audio driver có rủi ro cao hơn cập nhật ứng dụng. Nếu âm thanh đang hoạt động và bạn không sửa driver, nên bỏ qua bước này.

## 7. Cập nhật repo `whisplay-ai-chatbot`

```bash
cd "$HOME/whisplay-ai-chatbot"
git status --short
git remote -v
```

`.env`, `data/`, model và file runtime cục bộ không được phép mất. Nếu worktree sạch hoặc chỉ có các file ignored:

```bash
git remote set-url origin https://github.com/k07121996/whisplay-ai-chatbot-rev.git
git fetch origin master
git switch master
git pull --ff-only origin master
```

Nếu lịch sử image v1.2.1 không thể fast-forward, dùng clone sạch:

```bash
cd "$HOME"
mv whisplay-ai-chatbot "whisplay-ai-chatbot.before-$DEPLOY_TAG"
git clone --branch master https://github.com/k07121996/whisplay-ai-chatbot-rev.git whisplay-ai-chatbot
cp -a "$BACKUP_DIR/chatbot.env" "$HOME/whisplay-ai-chatbot/.env"
mkdir -p "$HOME/whisplay-ai-chatbot/data" "$HOME/whisplay-ai-chatbot/skills" "$HOME/whisplay-ai-chatbot/plugins"
cp -a "$BACKUP_DIR/data/." "$HOME/whisplay-ai-chatbot/data/" 2>/dev/null || true
cp -a "$BACKUP_DIR/skills/." "$HOME/whisplay-ai-chatbot/skills/" 2>/dev/null || true
cp -a "$BACKUP_DIR/plugins/." "$HOME/whisplay-ai-chatbot/plugins/" 2>/dev/null || true
```

Xác nhận `.env` LLM8850 vẫn tồn tại:

```bash
cd "$HOME/whisplay-ai-chatbot"
test -f .env || { echo "ERROR: missing .env"; exit 1; }
grep -E '^(ASR_SERVER|LLM_SERVER|TTS_SERVER|VISION_SERVER|IMAGE_GENERATION_SERVER)=' .env
git log -1 --oneline
```

Không in toàn bộ `.env` ra terminal nếu trong đó có API key.

## 8. Cài dependency và build chatbot

Image đã có phần lớn dependency. Có hai mức cập nhật:

### Cách nhanh, phù hợp khi image đang hoạt động tốt

```bash
cd "$HOME/whisplay-ai-chatbot"
source "$HOME/.nvm/nvm.sh" 2>/dev/null || true
node -v
npm install
npm run build
```

`npm run build` sẽ compile TypeScript và thử đăng ký chatbot với daemon.

### Cách đầy đủ, dùng khi có dependency Python/font/emoji mới

```bash
cd "$HOME/whisplay-ai-chatbot"
bash install_dependencies.sh
npm run build
```

Script đầy đủ chạy `apt`, `pip`, tải font/emoji và bảo đảm Node.js 20. Nó mất nhiều thời gian hơn nhưng không cài lại LLM8850.

Sau khi build, cập nhật biến môi trường mới mà vẫn giữ giá trị hiện tại:

```bash
cd "$HOME/whisplay-ai-chatbot"
cp -a .env "$BACKUP_DIR/chatbot.env.before-upgrade"
bash upgrade-env.sh
```

Kiểm tra khác biệt cấu hình:

```bash
diff -u "$BACKUP_DIR/chatbot.env.before-upgrade" .env || true
```

Với UI mới, có thể thêm:

```dotenv
WHISPLAY_IDLE_DIM_MS=30000
WHISPLAY_IDLE_BRIGHTNESS=25
```

## 9. Đăng ký và chạy chatbot qua daemon

Đăng ký lại bằng đường dẫn repo hiện tại:

```bash
cd "$HOME/whisplay-ai-chatbot"
node scripts/register-whisplay-daemon-app.js
```

Kết quả mong đợi:

```text
[DaemonRegister] app registered to whisplay-daemon
```

Kiểm tra app:

```bash
whisplay service status
```

Chạy app:

```bash
whisplay service start
```

Hoặc trên Whisplay desktop: click để chọn `AI Chatbot`, sau đó giữ nút để mở.

Không bật lại `chatbot.service` khi `whisplay-daemon.service` đang chạy. `startup.sh` mới cũng chủ động từ chối cài legacy service nếu phát hiện daemon.

## 10. Kiểm tra sau triển khai

### Service và app

```bash
systemctl status whisplay-daemon.service --no-pager
whisplay service status
pgrep -af 'whisplay_daemon|run_chatbot|dist/index.js|chatbot-ui.py'
```

Chỉ nên có một daemon sở hữu phần cứng và một chatbot khi app đang chạy.

### Log

```bash
journalctl -u whisplay-daemon.service -n 100 --no-pager
tail -n 100 "$HOME/.whisplay-daemon/daemon-app.log" 2>/dev/null || true
tail -n 100 "$HOME/whisplay-ai-chatbot/chatbot.log" 2>/dev/null || true
```

### Checklist phần cứng

1. Whisplay desktop xuất hiện sau boot.
2. AI Chatbot có trong danh sách app.
3. Giữ nút mở chatbot.
4. LCD hiển thị đúng UI mới và boot animation.
5. Nhấn giữ để nói, thả để gửi.
6. Double-click mở camera nếu camera được bật.
7. Bốn click nhanh thoát app về desktop theo daemon mặc định.
8. Microphone thu được âm thanh và loa phát TTS.
9. LLM8850 vẫn trả lời offline.
10. Idle dim hoạt động và nhấn nút khôi phục độ sáng.

### Kiểm tra LLM8850 không bị ảnh hưởng

Không thay đổi các đường dẫn model hoặc service LLM8850 nếu `.env` cũ đang hoạt động. Kiểm tra các giá trị provider:

```bash
cd "$HOME/whisplay-ai-chatbot"
grep -E '^(ASR_SERVER|LLM_SERVER|TTS_SERVER)=' .env
```

Sau đó gửi một câu hỏi khi đã ngắt Internet để xác nhận ASR, LLM và TTS vẫn chạy offline.

## 11. Khởi động chatbot tự động sau boot (tùy chọn)

Mặc định daemon hiển thị desktop và người dùng mở app bằng nút. Nếu muốn chatbot tự mở, tạo service oneshot sau khi daemon sẵn sàng:

```bash
NODE_BIN="$(command -v node)"
WHISPLAY_BIN="$(command -v whisplay)"
echo "node=$NODE_BIN"
echo "whisplay=$WHISPLAY_BIN"
```

Chỉ tiếp tục khi cả hai đường dẫn đều hợp lệ:

```bash
sudo tee /etc/systemd/system/whisplay-chatbot-autostart.service >/dev/null <<EOF
[Unit]
Description=Launch AI Chatbot through Whisplay daemon
After=whisplay-daemon.service network.target
Requires=whisplay-daemon.service

[Service]
Type=oneshot
User=pi
Environment=HOME=/home/pi
Environment=PATH=$(dirname "$NODE_BIN"):/usr/local/bin:/usr/bin:/bin
WorkingDirectory=/home/pi/whisplay-ai-chatbot
ExecStartPre=/bin/sleep 3
ExecStart=$WHISPLAY_BIN service start
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now whisplay-chatbot-autostart.service
```

Kiểm tra:

```bash
systemctl status whisplay-chatbot-autostart.service --no-pager
whisplay service status
```

## 12. Rollback ứng dụng

Nếu daemon hoặc chatbot mới không hoạt động:

```bash
whisplay service stop 2>/dev/null || true
sudo systemctl disable --now whisplay-chatbot-autostart.service 2>/dev/null || true
sudo systemctl disable --now whisplay-daemon.service 2>/dev/null || true
```

Khôi phục repo chatbot cũ nếu đã dùng phương án clone sạch:

```bash
cd "$HOME"
mv whisplay-ai-chatbot "whisplay-ai-chatbot.failed-$DEPLOY_TAG"
mv "whisplay-ai-chatbot.before-$DEPLOY_TAG" whisplay-ai-chatbot
```

Khôi phục `.env` nếu chỉ cần rollback cấu hình:

```bash
cp -a "$BACKUP_DIR/chatbot.env" "$HOME/whisplay-ai-chatbot/.env"
```

Bật lại chế độ legacy của image:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now chatbot.service
systemctl status chatbot.service --no-pager
```

Nếu đã cài lại kernel/audio driver và phần cứng không còn hoạt động, ưu tiên khôi phục image/thẻ nhớ đã backup hoặc cài lại driver tương ứng với kernel hiện tại; rollback riêng source code không tự gỡ kernel module đã cài.

## 13. Cập nhật lần sau

Sau khi migration thành công, các lần cập nhật tiếp theo ngắn hơn:

```bash
cd "$HOME/Whisplay"
git pull --ff-only origin main
bash daemon/install_whisplay_daemon_service.sh

cd "$HOME/whisplay-ai-chatbot"
git pull --ff-only origin master
npm install
npm run build
bash upgrade-env.sh
whisplay service restart
```

Chỉ chạy `sudo bash ~/Whisplay/install_driver.sh` và reboot khi commit mới thực sự thay đổi audio/kernel driver.
