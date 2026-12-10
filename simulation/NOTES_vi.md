# Sandbox 06: I Left 100 AIs Alone. They Invented Money

Giai đoạn 1: chỉ có kinh tế (trao đổi, tích trữ, lặn sò). Chưa có thuê lính hay nổi dậy.

## Chạy

- Nhấp đúp `run_batch.bat`: cài numpy + matplotlib, chạy 100 seed × 300 thế hệ.
- Số worker tự động, tối đa 60 (tránh lỗi 61 handle của Windows).
- Hoặc chạy tay:

```
python run_batch.py --seeds 100 --gens 300
python run_batch.py --seeds 50 --gens 300 --shell-find 0.35 --out results_rare_shells
```

Kết quả trong `results/`:
- `summary.json`: kết cục của từng seed, chuỗi "thời đại tiền tệ", thế hệ đầu tiên mỗi món thành tiền
- `summary_eras.png`: tổng quan các thời đại tiền tệ của mọi seed
- `seed_XXX.csv` và `seed_XXX.png`: số liệu từng thế hệ

## Replay một seed để tìm khoảnh khắc cho video

```
python replay.py --seed 4 --gens 0 125
```

Chạy lại y hệt seed đó, xuất toàn bộ sự kiện (trao đổi, lặn được sò, chết đói) của các thế hệ đã chọn
vào `replays/`, và in ra "khoảnh khắc tiền tệ": một agent nhận món nó không ăn được, rồi dùng chính món đó đổi lấy đồ ăn.
Kết quả chỉ tái lập được trên cùng phiên bản numpy.

## Thế giới

| Làng | Làm ra | Ăn |
|---|---|---|
| fisher | cá (thối 60%/ngày) | quả |
| gardener | quả (hỏng 20%/ngày) | ngũ cốc |
| forester | ngũ cốc (hỏng 3%/ngày) | cá |

Vỏ sò: không ai ăn, không bao giờ hỏng, chỉ lặn được ở rạn san hô (70% mỗi lần lặn),
có chút giá trị trang sức. Không có dòng code nào định nghĩa "tiền". Một món được tính là tiền
khi agent chấp nhận nhận nó dù không ăn được (trao đổi gián tiếp).

Tiến hóa: thuật toán di truyền riêng cho từng làng. Gen gồm mức đánh giá 4 món hàng và xác suất đi lặn.
Fitness = số bữa ăn trong đời + một chút điểm trang sức.

## Tìm khoảnh khắc kể chuyện

```
python story_moments.py --seed 17 --gens 0 6 8 10 16 27 35 60 71 100
```

Với mỗi thế hệ: ai chết đầu tiên, ai lỡ cơ hội đổi hàng nhiều nhất, ai bị thối nhiều cá nhất, giao dịch đầu tiên,
khoảnh khắc tiền tệ đầu tiên cho từng món, tiền bị thối trong tay, thợ lặn chăm nhất, người giàu vỏ sò nhất.
Lưu ý: số # của agent là "chỗ" trong làng, không phải cùng một người qua các thế hệ.
Mỗi thế hệ là một lứa dân làng mới mang chiến lược thừa hưởng.

## Giai đoạn 2: giá cả, thừa kế, trộm cắp, lính gác, nổi dậy

Nhấp đúp `run_batch2.bat` (100 seed). Mỗi seed chạy lại giai đoạn 1 (300 thế hệ), rồi chạy giai đoạn 2 (350 thế hệ):

| Bước | Thế hệ | Luật mới |
|---|---|---|
| 0 | 0–99 | Mua đồ ăn bằng vỏ sò theo giá mặc cả (may rủi + người đói yếu thế); vỏ sò không giới hạn; con cháu trong nhà thừa kế vỏ sò, 30% chôn theo người mất |
| 1 | 100–199 | + trộm (bị bắt: mất 5 vỏ sò, phạt 5 ngày) và thuê người đói làm lính gác (chỉ người có từ 3 lần mức vỏ sò trung bình, và đủ tiền trả lương 10 ngày) |
| 2 | 200–349 | + nổi dậy: người nghèo đứng lên khi đủ người khác đã đứng lên (ngưỡng tiến hóa, giảm khi đói); chỉ nhắm vào người có từ 6 lần mức vỏ sò trung bình; nhà người giàu tự phòng thủ (sức 10, mỗi lính +4); mỗi cuộc cách nhau ít nhất 30 ngày; đi nổi dậy mất 1 ngày công, thua thì phạt 6 ngày và mất nửa số vỏ sò; thắng thì chia kho vỏ sò của người đó |

Giá chợ tự điều chỉnh theo lượng tiền (1 bữa ≈ vỏ sò trung bình mỗi người / 5).
Gen mới tiến hóa: vỏ sò để dành, xu hướng trộm, lương trả/nhận làm lính, số lính muốn thuê, ngưỡng nổi dậy, tỷ lệ cho đi.
Tài sản đi theo nhà (người kế tiếp ở nhà i thừa kế vỏ sò của nhà i); thói quen học từ người thành công trong làng.

Kết quả trong `results2/`: `summary2.json`, `summary2.png`, và `seed_XXX.png` (Gini, trộm, lính, nổi dậy theo thế hệ).

Gen của luật chưa mở khóa (trộm, lính, nổi dậy) không đột biến trước khi luật được bật, để tránh trôi ngẫu nhiên.
Mỗi thế hệ có thêm số liệu chẩn đoán: f_refuse (người bán từ chối nhận vỏ sò), f_noshell, f_afford, f_save, base_price.

## Dò khoảnh khắc giai đoạn 2

```
python story_moments2.py --seeds 21 55 35
```

Mỗi cuộc nổi dậy: thế hệ, ngày, người cầm đầu, người bị lật, số người tham gia, số vỏ sò chia được, thắng hay thua,
người cầm đầu cuối đời giàu thứ mấy, và nhà của người cầm đầu cùng nhà bị lật đứng hạng mấy sau 1, 5, 10 thế hệ.
Kết quả lưu ở replays/p2_seed_XXX.json (có toàn bộ tài sản từng nhà qua từng thế hệ).
Batch giai đoạn 2 giờ có thêm wealth_fisher / wealth_gardener / wealth_forester (tỷ lệ tài sản mỗi làng).

## Thí nghiệm: làng nào giàu? (chỉ đổi tốc độ hỏng của hàng)

Nhấp đúp `run_rot_experiment.bat`: chạy 100 seed với cá để lâu / ngũ cốc thối nhanh (swapped),
rồi 100 seed với mọi đồ ăn hỏng như nhau (equal). Mỗi seed tiến hóa lại từ đầu (tiền phải tự xuất hiện lại).
Kết quả: results_rot_swapped/summary_rot.json và results_rot_equal/summary_rot.json.

## Control experiments for the video's explanation
- `python run_rot_experiment.py --name fairhaggle --rot 0.6 0.2 0.03 --hunger-price 0`: normal spoilage, but hunger no longer moves haggled prices. Result: forest village still richest in 100/100 worlds (median share 61%). The bargaining explanation is rejected.
- `python mechanism_probe.py`: fishers lose ~25% of their catch to rot, foresters ~3%; foresters pay for more meals with grain and spend fewer shells (net positive in 8/10 worlds).
- `python run_batch.py --seeds 100 --gens 300` (8-day starvation): shells became money in 99/100 worlds; first money fruit 44 / grain 31 / fish 19 / shell 6.
