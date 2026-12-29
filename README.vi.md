# Smart Dehumidifier

Biến máy hút ẩm thường thành thiết bị thông minh trong Home Assistant, chỉ cần một ổ cắm thông minh có đo điện và một cảm biến độ ẩm.

[English](README.md)

> **Về dự án này:** Mình là dân tay ngang, không biết code. Mình chỉ nêu ý tưởng từ nhu cầu ở nhà, còn toàn bộ code do [Claude](https://claude.ai) (AI của Anthropic) viết. Bạn dùng thì lưu ý điều này giúp mình. Rất mong được mọi người báo lỗi, góp ý và sửa code.

## Tính năng

- Đặt riêng độ ẩm **bật** và độ ẩm **tắt**, chỉnh được ngay trên dashboard
- **Bù độ lệch** khi máy và cảm biến phòng đo khác nhau
- Báo **két nước đầy hoặc chưa lắp** khi công suất xuống dưới ngưỡng bạn đặt, kể cả khi két đã đầy sẵn từ lúc bật máy
- Tự xóa cảnh báo và hút tiếp sau khi bạn đổ nước
- Bấm nút trên ổ cắm thì Home Assistant làm theo, không bật/tắt ngược lại
- Có thời gian nghỉ tối thiểu giữa hai lần tự bật/tắt để bảo vệ máy nén
- Tự gửi lại lệnh nếu ổ cắm không nhận; tắt máy nếu cảm biến độ ẩm im lặng quá lâu

## Hình ảnh

<table>
<tr><th>Thẻ điều khiển</th><th>Trang thiết bị</th></tr>
<tr>
<td valign="top"><img src="https://raw.githubusercontent.com/haigaru/ha-smart-dehumidifier/main/images/card.png" alt="Thẻ điều khiển" width="280"></td>
<td valign="top"><img src="https://raw.githubusercontent.com/haigaru/ha-smart-dehumidifier/main/images/device.png" alt="Trang thiết bị" width="520"></td>
</tr>
</table>

<table>
<tr><th>Trang cài đặt</th></tr>
<tr>
<td valign="top"><img src="https://raw.githubusercontent.com/haigaru/ha-smart-dehumidifier/main/images/setup.png" alt="Trang cài đặt" width="280"></td>
</tr>
</table>

## Yêu cầu

- Home Assistant 2026.10 trở lên
- Máy hút ẩm **tự chạy lại khi có điện** (thường là máy nút cơ). Hãy đặt máy ở chế độ hút liên tục: nếu máy tự dừng theo độ ẩm của nó thì công suất cũng thấp và sẽ bị báo nhầm là đầy nước.

## Cài đặt

**HACS:** ⋮ → Custom repositories → thêm `https://github.com/haigaru/ha-smart-dehumidifier`, loại **Integration** → tải về → khởi động lại Home Assistant.

**Thủ công:** chép `custom_components/smart_dehumidifier` vào thư mục `custom_components` của Home Assistant rồi khởi động lại.

Sau đó vào **Cài đặt → Thiết bị & dịch vụ → Thêm tích hợp → Smart Dehumidifier**.

## Chọn ngưỡng báo nước đầy

Ghi lại công suất ở ba trạng thái rồi chọn một số nằm giữa hai dòng đầu. Ví dụ đo trên máy của mình:

| Trạng thái | Công suất |
|---|---|
| Két đầy, máy tự dừng | dưới 1 W |
| Chỉ chạy quạt | 18–25 W |
| Đang hút ẩm | 115–173 W |

→ Đặt **5 W**.

## Bù độ lệch độ ẩm

Độ lệch = số trên máy trừ số của cảm biến phòng. Ví dụ máy hiện 70%, cảm biến báo 73% thì điền **-3**. Mức bật, mức tắt và độ ẩm trên thẻ đều tính theo số đã bù.

## Các entity

| Entity | Ý nghĩa |
|---|---|
| Máy hút ẩm | Bật là cho phép tự chạy, tắt là dừng hẳn. Độ ẩm đặt trên thẻ là **mức tắt**. |
| Két nước đầy | Bật khi két đầy hoặc chưa lắp |
| Tình trạng | Tắt, đang chờ, đang hút, két đầy, mất cảm biến, ổ cắm mất kết nối |
| Mức bật, Mức tắt, Độ lệch độ ẩm, Ngưỡng báo nước đầy | Chỉnh trực tiếp |

Bấm bật bằng tay thì máy chạy luôn nếu độ ẩm còn trên mức tắt, không đợi tới mức bật. Khi két đầy, ổ cắm vẫn bật để nhận ra lúc bạn đổ nước.

## Ví dụ: gửi thông báo

```yaml
alias: Máy hút ẩm - Báo két nước đầy
mode: single
triggers:
  - trigger: state
    entity_id: binary_sensor.may_hut_am_tank_full
    to: "on"
actions:
  - action: notify.notify
    data:
      title: Máy hút ẩm
      message: Két nước đã đầy hoặc chưa lắp.
```

## Giấy phép

[MIT](LICENSE)
