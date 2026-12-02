"""Giải thích phục vụ học tập cho 32 mã S7/S8; chỉ đọc, không chấm điểm hay sửa D1–D8.
Khái niệm định tính dựa trên slide S7 Candlestick, S8 Chart Pattern;
ngưỡng nhận diện cụ thể thuộc thuật toán D3 (giả định nghiên cứu).
"""

# code: (loại, thông điệp chính, tâm lý thị trường, xác nhận cần quan sát, lưu ý dễ nhầm)
_RAW = {
'DOJI': ('Lưỡng tính', 'Giá mở cửa và đóng cửa gần như bằng nhau, thân nến rất nhỏ. Doji đứng riêng thường mang tính trung lập, thể hiện sự lưỡng lự chứ chưa kết luận đảo chiều.', 'Trong phiên có giằng co nhưng hai phe không giữ được lợi thế đến lúc đóng cửa. Sau đà tăng hoặc giảm kéo dài, Doji có thể cảnh báo động lượng đang chững lại.', 'Xem xu hướng và vùng hỗ trợ/kháng cự trước Doji; đợi nến tiếp theo phá vùng cao/thấp hoặc một tổ hợp nến xác nhận hướng.', 'Doji giữa vùng đi ngang xuất hiện thường xuyên; không tự động coi Doji là dấu hiệu MUA hoặc BÁN.'),
'HAMMER': ('Thiên hướng tăng khi xuất hiện sau giảm', 'Thân nến nhỏ nằm gần phía trên biên độ, bóng dưới dài; thường được xét sau đà giảm.', 'Bên bán đẩy giá xuống sâu nhưng bên mua kéo giá hồi lên gần mức mở cửa, cho thấy lực cầu phản kháng.', 'Chờ nến sau đóng cửa vượt đỉnh Hammer hoặc thêm dấu hiệu hỗ trợ/khối lượng phù hợp.', 'Nếu xuất hiện sau đà tăng thì hình dạng tương tự thường được gọi Hanging Man; vị trí trong xu hướng rất quan trọng.'),
'INVERTED_HAMMER': ('Có thể đảo chiều tăng sau giảm', 'Thân nhỏ gần đáy nến, bóng trên dài, bóng dưới ngắn, hình dạng như búa ngược.', 'Bên mua thử kéo giá lên nhưng chưa duy trì được ưu thế; vẫn có dấu hiệu cung cầu đang thay đổi.', 'Ưu tiên xác nhận bằng nến tăng tiếp theo vượt vùng đỉnh bóng nến.', 'Không nhầm với Shooting Star: hình dạng tương tự nhưng bối cảnh thường là sau xu hướng tăng.'),
'HANGING_MAN': ('Cảnh báo rủi ro suy yếu sau tăng', 'Thân nhỏ, bóng dưới dài tương tự Hammer nhưng thường nằm sau một nhịp tăng.', 'Áp lực bán đã kéo giá xuống trong phiên dù cuối phiên lực mua kéo lại; có thể báo lực mua không còn áp đảo.', 'Xem nến giảm kế tiếp, đặc biệt đóng cửa dưới thân hoặc đáy mẫu hình.', 'Không coi một Hanging Man đơn độc là xác nhận đảo chiều giảm.'),
'SHOOTING_STAR': ('Cảnh báo đảo chiều giảm sau tăng', 'Thân nhỏ gần đáy nến và bóng trên dài; thường xuất hiện sau xu hướng tăng.', 'Bên mua thử đẩy giá lên nhưng bị bên bán ép xuống gần vùng mở cửa.', 'Chờ nến giảm sau đó hoặc phá xuống đáy Shooting Star để củng cố cảnh báo.', 'Nến có bóng trên dài trong thị trường đi ngang thường có giá trị tín hiệu yếu hơn.'),
'BULLISH_ENGULFING': ('Tổ hợp đảo chiều tăng tiềm năng', 'Hai nến: nến giảm trước, nến tăng sau có thân bao trùm thân nến trước theo cách nhận diện Engulfing.', 'Bên mua chuyển từ thế yếu sang áp đảo trong phiên thứ hai.', 'Kiểm tra bối cảnh giảm trước đó, vùng hỗ trợ và việc giá duy trì trên vùng thân mẫu hình.', 'Bao trùm thân nến không đồng nghĩa bao trùm cả bóng nến; biến động ngẫu nhiên ở vùng đi ngang dễ gây nhiễu.'),
'BEARISH_ENGULFING': ('Tổ hợp đảo chiều giảm tiềm năng', 'Hai nến: nến tăng trước, nến giảm sau có thân bao trùm thân nến trước.', 'Bên bán giành ưu thế sau giai đoạn bên mua kiểm soát.', 'Chú ý xu hướng tăng trước đó, kháng cự và nến tiếp theo tiếp diễn giảm.', 'Không nên kết luận tín hiệu bán chỉ từ một tổ hợp nếu chưa rõ xu hướng.'),
'BULLISH_HARAMI': ('Cảnh báo đà giảm chững lại', 'Nến thứ hai có thân nhỏ nằm trong thân nến giảm lớn trước đó.', 'Biên độ thân thu hẹp cho thấy bên bán giảm mức độ áp đảo, khả năng xuất hiện giai đoạn cân bằng.', 'Chờ nến sau tăng vượt biên trên hoặc vùng cản gần của cấu trúc.', 'Harami là dấu hiệu cảnh báo, không bảo đảm đảo chiều ngay.'),
'BEARISH_HARAMI': ('Cảnh báo đà tăng chững lại', 'Nến thứ hai có thân nhỏ nằm trong thân nến tăng lớn trước đó.', 'Lực mua không tiếp tục mở rộng thân nến; tâm lý bắt đầu do dự.', 'Chờ nến xác nhận suy yếu hoặc giá phá xuống vùng hỗ trợ gần.', 'Trong xu hướng mạnh, Harami có thể chỉ là một nhịp nghỉ ngắn.'),
'MORNING_STAR': ('Tổ hợp đảo chiều tăng tiềm năng', 'Thường gồm ba nến: nến giảm mạnh, nến thân nhỏ thể hiện lưỡng lự, rồi nến tăng phục hồi.', 'Bên bán dần kiệt lực, thị trường chuyển qua cân bằng rồi bên mua giành lại ưu thế.', 'Quan sát độ phục hồi của nến thứ ba so với thân nến đầu và vùng hỗ trợ.', 'Trong thị trường cổ phiếu, không bắt buộc phải có khoảng trống giá như ví dụ lý thuyết ở một số thị trường.'),
'EVENING_STAR': ('Tổ hợp đảo chiều giảm tiềm năng', 'Thường gồm ba nến: nến tăng mạnh, nến thân nhỏ, rồi nến giảm trở lại.', 'Bên mua mất ưu thế qua nến do dự và bên bán chiếm quyền kiểm soát.', 'Quan sát nến giảm thứ ba và phản ứng quanh vùng kháng cự.', 'Một nhịp nghỉ sau tăng không nhất thiết trở thành xu hướng giảm.'),
'PIERCING': ('Tổ hợp đảo chiều tăng tiềm năng', 'Sau nến giảm, nến tăng kế tiếp đóng cửa xuyên vào phần đáng kể của thân nến giảm trước.', 'Bên mua phản công sau khi bên bán mở đầu phiên mạnh.', 'Ưu tiên bối cảnh xu hướng giảm và kiểm tra sức mạnh nến tăng tiếp theo.', 'Độ xuyên sâu vào thân nến, khoảng trống giá và quy tắc cụ thể phụ thuộc thị trường/thuật toán.'),
'DARK_CLOUD_COVER': ('Tổ hợp đảo chiều giảm tiềm năng', 'Sau nến tăng, nến giảm kế tiếp đóng cửa lấn sâu vào thân nến tăng trước.', 'Bên bán phủ nhận một phần đà tăng trước đó.', 'Xác nhận bằng nến giảm tiếp theo và vùng kháng cự trước đó.', 'Không coi một phiên điều chỉnh nhỏ là xác nhận xu hướng giảm mới.'),
'DOUBLE_TOP': ('Đảo chiều giảm tiềm năng', 'Hai đỉnh có độ cao tương đương, ở giữa là một đáy tạo đường cổ (neckline).', 'Giá hai lần thử vượt vùng đỉnh nhưng gặp cung bán; bên mua có dấu hiệu hụt sức.', 'Quan sát đóng cửa phá xuống đường cổ và khối lượng/nhịp kiểm tra lại sau phá vỡ.', 'Hai đỉnh chưa phá neckline vẫn có thể chỉ là tích lũy đi ngang.'),
'DOUBLE_BOTTOM': ('Đảo chiều tăng tiềm năng', 'Hai đáy gần cùng vùng giá, giữa hai đáy có đỉnh tạo đường cổ (neckline).', 'Bên bán thử đẩy giá thấp thêm lần hai nhưng bị đỡ lại; lực cầu có thể dần mạnh lên.', 'Chờ đóng cửa vượt neckline và theo dõi khối lượng, retest, độ bền vùng đột phá.', 'Mới có hai đáy mà chưa vượt neckline vẫn chỉ là ứng viên chờ xác nhận.'),
'TRIPLE_TOP': ('Đảo chiều giảm tiềm năng', 'Ba lần thử vùng đỉnh tương đương nhưng không duy trì bứt phá.', 'Cung xuất hiện nhiều lần gần vùng cản, gợi ý lực mua suy yếu.', 'Chờ phá vùng hỗ trợ hoặc neckline phía dưới cấu trúc.', 'Phải phân biệt ba đỉnh với một vùng đi ngang chưa phá vỡ.'),
'TRIPLE_BOTTOM': ('Đảo chiều tăng tiềm năng', 'Ba lần giá kiểm tra cùng một vùng hỗ trợ rồi hồi lên.', 'Cầu liên tục hấp thụ áp lực bán quanh đáy.', 'Quan sát đóng cửa vượt vùng cản/neckline và mức tăng khối lượng khi phá.', 'Ba lần chạm đáy không bảo đảm phá lên; thủng hỗ trợ sẽ làm cấu trúc mất hiệu lực.'),
'HEAD_SHOULDERS': ('Đảo chiều giảm tiềm năng', 'Ba đỉnh với đỉnh giữa cao nhất (đầu), hai đỉnh bên là vai; nối hai đáy xen giữa tạo đường cổ.', 'Nhịp tăng cuối không vượt được đỉnh đầu, cho thấy khả năng suy giảm động lượng.', 'Chú ý giá phá xuống neckline và retest; khối lượng có thể hỗ trợ đánh giá.', 'Không áp đặt ba điểm đỉnh bằng mắt; phải xem vai–đầu–vai và đường cổ có được hình thành hợp lý hay không.'),
'INVERSE_HEAD_SHOULDERS': ('Đảo chiều tăng tiềm năng', 'Ba đáy với đáy giữa sâu nhất, hai đáy còn lại tạo vai; đường cổ nối các đỉnh xen giữa.', 'Áp lực bán ở đáy sau không còn tạo mức thấp mới như đáy đầu, cho thấy cầu cải thiện.', 'Chờ giá đóng trên neckline và theo dõi nhịp kiểm tra lại.', 'Hình dạng tương tự W nhưng có ba đáy với đáy giữa sâu hơn.'),
'ASCENDING_TRIANGLE': ('Thường thiên tăng nhưng cần phá vỡ', 'Đỉnh gần ngang nhau tạo kháng cự và các đáy nâng dần.', 'Bên mua sẵn sàng chấp nhận mức giá thấp nhất ngày càng cao; bên bán vẫn chặn tại cản.', 'Chờ đóng cửa phá kháng cự ngang; nếu phá xuống hỗ trợ thì kịch bản tăng yếu đi.', 'Slide S8 xếp các tam giác vào nhóm lưỡng tính; không mặc định sẽ phá lên.'),
'DESCENDING_TRIANGLE': ('Thường thiên giảm nhưng cần phá vỡ', 'Đáy gần ngang nhau và các đỉnh thấp dần.', 'Bên bán hạ dần mức chấp nhận bán, trong khi cầu giữ vùng hỗ trợ.', 'Chờ phá hỗ trợ ngang hoặc phá ngược lên đường đỉnh giảm.', 'Không mặc định giảm khi chưa phá vùng hỗ trợ.'),
'SYMMETRICAL_TRIANGLE': ('Lưỡng tính — chờ hướng phá', 'Các đỉnh thấp dần và đáy cao dần tạo vùng dao động thu hẹp.', 'Cung cầu dần cân bằng khi biên độ giá co lại.', 'Theo dõi giá phá cạnh trên hoặc dưới và xác nhận sau phá vỡ.', 'Hướng dự báo chỉ rõ hơn khi có breakout thực tế; cần lưu ý tín hiệu giả.'),
'RECTANGLE': ('Tích lũy hoặc tiếp diễn tùy bối cảnh', 'Giá dao động giữa hai vùng hỗ trợ/kháng cự tương đối ngang.', 'Cung và cầu luân phiên chi phối một vùng giá nhất định.', 'Chờ giá đóng ngoài vùng hộp; so với xu hướng trước khi tích lũy.', 'Không tự quyết định hướng tăng/giảm chỉ từ hình chữ nhật.'),
'BULL_FLAG': ('Tiếp diễn tăng tiềm năng', 'Sau nhịp tăng mạnh (cột cờ), giá điều chỉnh ngắn trong kênh hẹp nghiêng xuống hoặc ngang.', 'Nhà đầu tư chốt lời nhưng chưa phá nền của nhịp tăng chính.', 'Quan sát phá lên biên trên lá cờ, nến đóng và khối lượng.', 'Thiếu cột cờ rõ hoặc điều chỉnh quá sâu có thể chỉ là kênh giảm bình thường.'),
'BEAR_FLAG': ('Tiếp diễn giảm tiềm năng', 'Sau nhịp giảm mạnh, giá hồi trong kênh hẹp nghiêng lên hoặc ngang.', 'Lực mua hồi phục tạm thời nhưng xu hướng giảm trước đó có thể tiếp diễn.', 'Chờ phá xuống biên dưới lá cờ.', 'Giao dịch theo hướng bán khống chỉ là giả lập đối với bối cảnh cổ phiếu cơ sở Việt Nam.'),
'BULL_PENNANT': ('Tiếp diễn tăng tiềm năng', 'Sau cột cờ tăng, giá thu hẹp trong tam giác nhỏ.', 'Thị trường nghỉ ngắn sau xung lực tăng, biên độ giao dịch co lại.', 'Chờ phá lên cạnh trên tam giác nhỏ và nến đóng xác nhận.', 'Không nhầm với tam giác cân kéo dài thiếu cột cờ trước đó.'),
'BEAR_PENNANT': ('Tiếp diễn giảm tiềm năng', 'Sau cột cờ giảm, giá thu hẹp trong tam giác nhỏ.', 'Bên mua và bán tạm cân bằng trước khi có khả năng tiếp tục giảm.', 'Chờ phá xuống cạnh dưới tam giác nhỏ.', 'Đừng diễn giải như bán khống khả thi trên thị trường cơ sở nếu chưa có công cụ phù hợp.'),
'RISING_WEDGE': ('Thường cảnh báo suy yếu khi phá xuống', 'Hai đường xu hướng cùng dốc lên và hội tụ; độ cao dao động dần thu hẹp.', 'Giá vẫn tăng nhưng lực đẩy có thể mất dần, dễ xuất hiện phá vỡ xuống.', 'Quan sát phá xuống hỗ trợ dưới nêm và bối cảnh xu hướng lớn.', 'Nêm tăng có thể xuất hiện ở cả vị trí tiếp diễn lẫn đảo chiều; không suy luận chỉ từ tên.'),
'FALLING_WEDGE': ('Thường cảnh báo cải thiện khi phá lên', 'Hai đường xu hướng cùng dốc xuống và hội tụ.', 'Giá tạo mức thấp mới nhưng tốc độ giảm có thể chậm lại.', 'Quan sát phá lên biên trên nêm và xác nhận khối lượng.', 'Nêm giảm cũng có thể là tiếp diễn hoặc đảo chiều tùy vị trí.'),
'CUP_HANDLE': ('Tiếp diễn/tăng tiềm năng', 'Giá tạo đáy cong như chiếc cốc, hồi về vùng miệng cốc rồi điều chỉnh nhẹ tạo tay cầm.', 'Pha hồi phục có tổ chức, người mua hấp thụ lượng cung ở vùng cản.', 'Chờ phá vùng miệng cốc/tay cầm và đánh giá khối lượng.', 'Cốc không cân đối hoặc tay cầm quá sâu làm tín hiệu yếu; quy tắc độ sâu là giả định mã hóa.'),
'ROUNDING_TOP': ('Đảo chiều giảm chậm tiềm năng', 'Giá chuyển dần từ tăng sang đi ngang rồi giảm, tạo đỉnh cong dạng vòm.', 'Lực mua giảm dần theo thời gian, bên bán chiếm ưu thế từ từ.', 'Quan sát phá hỗ trợ của nền vòm và sự tăng tốc giảm.', 'Dạng cong dễ nhận diện chủ quan; thuật toán D3 dùng tiêu chí hình dạng cụ thể.'),
'ROUNDING_BOTTOM': ('Đảo chiều tăng chậm tiềm năng', 'Giá giảm chậm dần, tạo đáy tròn rồi phục hồi.', 'Áp lực bán cạn dần và cầu tích lũy trở lại.', 'Chờ vượt kháng cự của đáy tròn, chú ý thanh khoản.', 'Không đồng nhất mọi đoạn cong với mô hình đảo chiều; cần dữ liệu đủ dài.'),
}

PATTERN_GUIDES = {k:dict(orientation=v[0], overview=v[1], psychology=v[2], confirmation=v[3], caution=v[4]) for k,v in _RAW.items()}
assert len(PATTERN_GUIDES) == 32




# Hướng dẫn thực hành bổ sung: mô tả cấu trúc bằng dữ liệu giá, không suy đoán xu hướng tương lai.
# Nội dung mang tính giáo dục; D3/D6 vẫn là nguồn duy nhất về sự kiện và điểm thực tế.
_STRUCTURE = {
'DOJI': 'Tìm cây nến có giá mở cửa và đóng cửa xấp xỉ nhau; so bóng trên/bóng dưới và vị trí nó so với những nến trước. Một Doji thân nhỏ trong vùng đi ngang thường khác Doji sau chuỗi tăng hoặc giảm kéo dài.',
'HAMMER': 'Tìm nến sau nhịp giảm có bóng dưới nổi bật và thân nhỏ gần đỉnh biên độ. Đánh dấu đáy bóng nến làm mốc kiểm tra rủi ro và đỉnh nến làm mốc theo dõi phản ứng sau đó.',
'INVERTED_HAMMER': 'Tìm nến sau nhịp giảm có bóng trên dài, thân nhỏ gần đáy nến. Quan sát liệu các nến sau có vượt được vùng cao nhất của bóng trên hay không.',
'HANGING_MAN': 'Cùng hình dáng thân nhỏ và bóng dưới dài như Hammer, nhưng phải xuất hiện sau một nhịp tăng. Không nhầm vị trí xu hướng với hình dáng nến.',
'SHOOTING_STAR': 'Tìm bóng trên dài sau nhịp tăng: giá từng lên cao trong phiên rồi đóng cửa gần phần dưới của nến. Xem nó có xuất hiện ngay vùng kháng cự hay không.',
'BULLISH_ENGULFING': 'Chọn hai nến liên tiếp: nến đầu giảm, nến sau tăng và thân nến sau bao trùm thân trước. Đánh dấu cao/thấp của cả tổ hợp để xem nến kế tiếp phản ứng.',
'BEARISH_ENGULFING': 'Chọn hai nến liên tiếp: nến đầu tăng, nến sau giảm, thân sau bao trùm thân trước. Kiểm tra có xu hướng tăng hoặc kháng cự ngay trước khi xuất hiện không.',
'BULLISH_HARAMI': 'Tìm một thân nến giảm lớn rồi thân nến nhỏ nằm trong thân nến đầu; tập trung vào việc thị trường giảm tốc chứ không mặc định đảo chiều.',
'BEARISH_HARAMI': 'Tìm một thân nến tăng lớn rồi thân nhỏ nằm bên trong; so nến sau với biên trên/dưới của tổ hợp để theo dõi sự do dự.',
'MORNING_STAR': 'Khoanh đúng ba nến: giảm mạnh → thân nhỏ gần vùng thấp → tăng hồi phục. Xem nến thứ ba có lấy lại phần đáng kể thân nến thứ nhất không.',
'EVENING_STAR': 'Khoanh đúng ba nến: tăng mạnh → thân nhỏ gần vùng cao → giảm mạnh. Kiểm tra vị trí tổ hợp so với đỉnh gần nhất.',
'PIERCING': 'Đặt hai nến cạnh nhau: sau nến giảm, nến tăng đóng cửa sâu trong thân nến đầu. Xem độ hồi phục thay vì chỉ nhìn màu sắc.',
'DARK_CLOUD_COVER': 'Đặt hai nến cạnh nhau: nến tăng rồi nến giảm đóng sâu vào thân nến trước. Kiểm tra phản ứng giá gần vùng cản.',
'DOUBLE_TOP': 'Phải chỉ ra Đỉnh 1 → Đáy giữa → Đỉnh 2 theo đúng thứ tự thời gian. Nối hai đỉnh thành vùng kháng cự; đường cổ đi qua đáy giữa. Nếu thiếu một điểm thì chưa đủ cấu trúc M.',
'DOUBLE_BOTTOM': 'Phải chỉ ra Đáy 1 → Đỉnh giữa → Đáy 2 theo đúng thứ tự thời gian. Vùng hai đáy gần nhau là hỗ trợ, đường cổ qua đỉnh giữa. Nếu nhịp hồi giữa quá nông thì chữ W có thể chỉ là dao động giá.',
'TRIPLE_TOP': 'Đánh dấu ba đỉnh gần nhau và hai đáy ở giữa, sau đó xác định vùng hỗ trợ/neckline. Cần phân biệt ba lần thử cản với các đỉnh xoay nhỏ lặp trong vùng đi ngang.',
'TRIPLE_BOTTOM': 'Đánh dấu ba đáy gần nhau và hai đỉnh hồi ở giữa, xác định vùng kháng cự tương ứng. Quan sát liệu giá có thật sự rời vùng hỗ trợ hay vẫn đi ngang.',
'HEAD_SHOULDERS': 'Đánh dấu Vai trái → Đáy cổ 1 → Đầu cao hơn → Đáy cổ 2 → Vai phải thấp hơn đầu. Kẻ đường viền cổ qua hai đáy xen giữa.',
'INVERSE_HEAD_SHOULDERS': 'Đánh dấu Vai trái → Đỉnh cổ 1 → Đầu sâu nhất → Đỉnh cổ 2 → Vai phải. Kẻ đường cổ qua hai đỉnh xen giữa; chưa vượt đường cổ thì chưa hoàn tất xác nhận.',
'ASCENDING_TRIANGLE': 'Nối ít nhất hai đỉnh gần ngang để tạo cạnh kháng cự, nối các đáy cao dần tạo cạnh hỗ trợ. Xem khoảng cách hai cạnh có thu hẹp thật không.',
'DESCENDING_TRIANGLE': 'Nối ít nhất hai đáy gần ngang để tạo hỗ trợ, nối các đỉnh thấp dần tạo kháng cự. Không suy ra chắc chắn giảm nếu cạnh hỗ trợ chưa bị phá.',
'SYMMETRICAL_TRIANGLE': 'Kẻ cạnh trên qua các đỉnh thấp dần và cạnh dưới qua các đáy cao dần. Hai cạnh phải tiến gần nhau; cần chờ xác định phía phá vỡ.',
'RECTANGLE': 'Xác định ít nhất hai lần kiểm tra vùng trên và vùng dưới gần song song. Nhiều lần chạm biên cho thấy cấu trúc rõ hơn một vài điểm bất kỳ.',
'BULL_FLAG': 'Phải thấy một cột tăng trước đó, tiếp theo là kênh điều chỉnh ngắn tương đối song song. Vẽ riêng cột cờ và hai biên lá cờ.',
'BEAR_FLAG': 'Phải thấy một cột giảm rõ, sau đó giá hồi/đi ngang trong kênh ngắn. Vẽ cột cờ và các cạnh của pha điều chỉnh.',
'BULL_PENNANT': 'Tìm cột tăng rõ và vùng tích lũy tam giác nhỏ ngay sau đó; nếu không có cột cờ thì dễ nhầm với tam giác cân thông thường.',
'BEAR_PENNANT': 'Tìm cột giảm rõ và tam giác thu hẹp sau đó. Phân biệt cấu trúc ngắn tiếp diễn với tam giác tạo thành độc lập.',
'RISING_WEDGE': 'Kẻ hai cạnh cùng dốc lên nhưng hội tụ; cạnh hỗ trợ phải tăng nhanh hơn cạnh kháng cự. Chờ phản ứng khi giá phá khỏi nêm.',
'FALLING_WEDGE': 'Kẻ hai cạnh cùng dốc xuống nhưng hội tụ. Kiểm tra các đỉnh và đáy đều thấp dần nhưng biên độ hẹp lại.',
'CUP_HANDLE': 'Tìm đáy cốc cong tương đối rộng, hai vành gần cùng vùng giá, sau đó một pha điều chỉnh tay cầm ngắn và không quá sâu.',
'ROUNDING_TOP': 'Quan sát xu hướng chuyển từ tăng → đi ngang → giảm trên nhiều phiên, tạo hình vòm. Không lấy một vài nến uốn cong làm đỉnh vòng cung.',
'ROUNDING_BOTTOM': 'Quan sát xu hướng giảm chậm dần, giá tạo nền cong rồi hồi lên theo nhiều phiên. So diễn biến thanh khoản qua phần đáy nếu dữ liệu cho phép.',
}
assert set(_STRUCTURE)==set(PATTERN_GUIDES)


def _read_order(code):
    if code in ('DOJI',):
        return 'Đầu tiên nhận diện thân nến và bóng nến; sau đó kiểm tra xu hướng trước nến, vùng giá liên quan và phản ứng ở phiên tiếp theo. Nếu không đủ bối cảnh, nên để trạng thái trung lập.'
    if code in ('HAMMER','INVERTED_HAMMER','HANGING_MAN','SHOOTING_STAR','BULLISH_ENGULFING','BEARISH_ENGULFING','BULLISH_HARAMI','BEARISH_HARAMI','MORNING_STAR','EVENING_STAR','PIERCING','DARK_CLOUD_COVER'):
        return 'Bước 1: Xác định chính xác những nến tạo tổ hợp. Bước 2: Kiểm tra xu hướng trước đó. Bước 3: Xem vị trí hỗ trợ/kháng cự và khối lượng (nếu phù hợp). Bước 4: Đợi giá phiên sau cho bằng chứng tiếp diễn hoặc phủ nhận.'
    return 'Bước 1: Chỉ ra các đỉnh/đáy cấu thành trên biểu đồ. Bước 2: Kiểm tra xu hướng trước mẫu hình và khoảng thời gian hình thành. Bước 3: Vẽ đường hỗ trợ, kháng cự hoặc neckline từ điểm neo thật. Bước 4: Phân biệt ứng viên và breakout đã xác nhận. Bước 5: Kiểm tra khối lượng và khả năng phá vỡ giả.'


def display_pattern_guide(st, code, guide, historical=True):
    """Chỉ hiển thị hướng dẫn đào sâu, không sửa điểm D4/D6 hoặc gán thành công cho hiện tại."""
    st.markdown('### 1. Mẫu hình này là gì và báo hiệu điều gì?')
    st.markdown(f"**Tính chất:** {guide['orientation']}")
    st.write(guide['overview'])
    st.markdown('### 2. Nhận diện hình dạng trực tiếp trên biểu đồ')
    st.write(_STRUCTURE.get(code, guide['overview']))
    st.markdown('### 3. Tâm lý người mua và người bán')
    st.write(guide['psychology'])
    st.markdown('### 4. Khi nào tín hiệu mới đáng chú ý?')
    st.write(guide['confirmation'])
    st.markdown('### 5. Quy trình kiểm tra từng bước')
    st.write(_read_order(code))
    st.markdown('### 6. Khi nào mẫu hình có thể gây hiểu nhầm?')
    st.warning(guide['caution'])
    if code == 'DOJI':
        st.info('**Ví dụ với Doji:** Sau một đợt tăng dài, một Doji có thể biểu thị bên mua chững lại, nhưng không đồng nghĩa giá sẽ giảm ngay. Nếu giá vượt đỉnh Doji rồi tiếp tục tăng, giả thuyết suy yếu không được củng cố. Ở vùng đi ngang, Doji chủ yếu phản ánh sự do dự thông thường.')
    elif code == 'DOUBLE_BOTTOM':
        st.info('**Ví dụ với Hai đáy:** Giá tạo đáy 20, hồi lên 23, trở về vùng 20 rồi bật lên. Khi đó chỉ mới có cấu trúc W; vùng 23 là neckline. Nếu chưa đóng cửa vượt 23 theo tiêu chí được chọn, chưa thể nói mẫu hình đã xác nhận. Các giá này chỉ minh họa, không phải dữ liệu cổ phiếu đang xem.')
    elif code == 'DOUBLE_TOP':
        st.info('**Ví dụ với Hai đỉnh:** Giá tạo đỉnh 30, hạ về 27, hồi lại vùng 30 rồi yếu đi. Đường cổ khoảng 27; chưa phá xuống đường cổ thì đây mới là giả thuyết M. Giá chỉ mang tính minh họa.')
    st.markdown('### 7. Cách đọc kết quả của SmartSignal')
    st.write('Tên mẫu hình cho biết **giả thuyết cấu trúc**; trạng thái Đang hình thành/Chờ xác nhận/Đã xác nhận cho biết **mức tiến triển của tín hiệu**. Điểm D6 là đánh giá theo quy tắc nhiều yếu tố, không phải xác suất thành công. Trong lịch sử, kết quả D4 được đánh giá riêng bằng tiêu chí hậu nghiệm; không dùng kết quả đó để suy ngược rằng tín hiệu tại thời điểm xuất hiện chắc chắn đúng.')
    if historical:
        st.caption('Nguồn tham khảo định tính: slide S7/S8 và tài liệu phân tích mẫu hình người dùng cung cấp (trong đó PDF 25 trang là bài tổng hợp sách). Các ngưỡng số trong D3 là giả định mã hóa, không phải hằng số bắt buộc của tác giả.')
