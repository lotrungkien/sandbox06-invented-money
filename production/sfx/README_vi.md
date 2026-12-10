# Sandbox 06 – Âm thanh nhân vật (không có âm nền)

Bước chân, quần áo sột soạt, ngồi phịch xuống, ngã gục, cắn trái cây, trao cá / bao thóc / vỏ sò, lắc đầu "mm-mm",
ngáp, ngủ gật, đập ruồi, la "hey!" đuổi trộm, đám đông cầm đuốc, phá cửa, nhà đổ…
Mỗi âm được đặt **theo đúng frame trong 13 file .blend** (đọc trực tiếp chuyển động chân/tay của từng nhân vật và
camera đang bật ở frame đó): ai gần camera thì to, ai ngoài khung hình thì nhỏ, trái/phải theo vị trí trong hình.

## Render
Double-click `run_mix.bat` (cần Python 3.10+). Ra thư mục `out\`, 48 kHz / 24-bit stereo, dài đúng 14118 frame (588,25 s):

| file | nội dung |
|---|---|
| S06_sfx_steps.wav | bước chân |
| S06_sfx_foley.wav | quần áo, đồ vật, cắn, ngồi/ngã, cửa, nhà đổ, ruồi |
| S06_sfx_voices.wav | tiếng phát ra từ miệng nhân vật (mm-mm, ngáp, thở dài, gắng sức, ngáy, hét) |
| S06_sfx_crowd.wav | đám đông (đuốc nổi dậy, reo hò, chợ rì rầm, thất vọng) |
| S06_sfx_mix.wav | tất cả cộng lại (đã chừa 1 dB headroom) |

Trong DaVinci Resolve: đặt các file ở **frame đầu tiên của S06_01** (cùng chỗ với VO). Stem tách riêng để bạn chỉnh
từng nhóm; mức mặc định đã thấp hơn VO khoảng 8–10 dB.

Lệnh lẻ:
- `python mix_sfx.py --from 6707 --to 7782 --vo FullVO.mp3` → nghe thử một đoạn (frame toàn cục) có VO đè lên
- `python mix_sfx.py --master -3` → cả lớp nhỏ đi 3 dB

## Chỉnh / thay âm
- `cues.json`: danh sách mọi âm (`f` = frame, `slot`, `db`, `pan`, `why` = vì sao có âm đó). Sửa/xoá dòng rồi chạy lại.
- `sounds/<slot>/`: thư viện. Muốn thay một slot: bỏ file của bạn vào `sounds_user/<slot>/` (không cần xoá gì).
- `ELEVENLABS_PROMPTS.md`: prompt sẵn để tạo bằng ElevenLabs cho các giọng hiện đang tổng hợp bằng code.

## Nguồn
Ghi âm CC0 (Kenney, Lavender CC0, Warfork) + âm tổng hợp – xem `CREDITS.md`. Không cần ghi công.
`gen_cues.py`, `capture.py`, `analyze.py`, `objevents.py`, `heldlist.py`, `lib_build.py`: code đã tạo cues và thư viện
(chạy trên máy dựng, cần Blender/bpy + mã nguồn dựng cảnh) – để tham khảo, không cần chạy lại.
