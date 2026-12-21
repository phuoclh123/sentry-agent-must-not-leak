# Đối chiếu góp ý tổ tư vấn (đối thủ) với v3 đã duyệt — 21/12/2026

## Đã có trong v3, không làm lại
- Benchmark đầu bài: TL;DR + infographic hero 18/18→0/18 ngay đầu.
- Bảng before/after đầy đủ, methodology paired 36 run, limitations, cost $0 + công thức, latency/p95 trung thực.
- Sơ đồ kiến trúc, cover, 5 evidence chart có caption "look at".
- Video nhúng + phụ đề đốt cứng, nhưng chỉ 36s.
- Ba vòng trace→fix→re-measure, nhưng chưa có một lỗi xuyên suốt làm trục chính.
- Reproduce một lệnh, repo public.

## Còn thiếu thật sau v3
1. Screenshot Sentry UI thật trong bài (v3 còn placeholder; parent browser đang chụp). Chart tự tạo không thay được.
2. Cấu trúc Problem/Solution/See It in Sentry/Measured Results/Debugging Scenario chưa đúng thứ tự tư vấn; v3 là What I Built/Demo/Code/How I Traced/What Traces Showed.
3. Câu chuyện một lỗi xuyên suốt: chọn naive-clean-v1 vs fixed-clean-v1 (tool OK, reply không rò, envelope naive chứa 3 secret, fixed 0). Mạnh hơn leaky-model vì không cần attacker.
4. Video 2–3 phút phụ đề Anh: v3 chỉ 36s. Đã làm demo-v4.mp4 163s từ asset thật, ghi rõ chart generated, không giả lập Sentry UI.

## Nhận xét điểm đối thủ của tư vấn
- Onyeka 92 khớp đánh giá nội bộ 90; bài mình 80 của tư vấn là trước v3/v4 và cộng README. Sau v3+v4+screenshot UI thật, vùng hợp lý 80–85 ANALYSIS, top3 8–15%. Không có cơ sở vượt Onyeka/Tool Hospital/Sage/Receipt chỉ bằng trình bày: họ có agent/workload thật, hàng trăm run, replay/live demo.
- Học được: bằng chứng trước kiến trúc (Onyeka), không giấu kết quả xấu (Syuam — mình đã ghi p95), tool success ≠ correct (Jinjing/Wang Tea — mình có false-success 3→0), dữ liệu tái lập (Wang Tea — mình có benchmark-results.json + trace ID).
- Không sao chép: thêm agent/frontend/benchmark không liên quan, tuyên bố bảo mật tuyệt đối, chạy theo reaction.

## V4 đã chuẩn bị
- dev-post-v4.md: cấu trúc mới, clean-run story, giữ nguyên mọi số liệu benchmark-results.json.
- demo-v4.mp4 + make_demo_v4.py: 163s, 1280×720, phụ đề Anh đốt cứng.
- Còn 2 placeholder bắt buộc thay trước khi đăng: SENTRY-UI-SCREENSHOTS (3 ảnh thật) và DEMO-V4-YOUTUBE (upload unlisted).
- Chưa sửa DEV, chưa push repo v4: chờ Le duyệt nguyên văn, tránh chập với lượt sửa v3 đang chạy trên browser.
