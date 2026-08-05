from product_crawler.spiders.viettelstore import ViettelStoreSpider


def test_rejects_review_form_as_specification():
    spider = ViettelStoreSpider()
    assert not spider.is_valid_spec_pair(
        "Gửi Bằng cách điền và gửi thông tin, bạn đồng ý với Điều khoản sử dụng của ViettelStore",
        "Tuyệt vời 75 Rất tốt 6 Bình thường 0",
    )


def test_accepts_real_specification():
    spider = ViettelStoreSpider()
    assert spider.is_valid_spec_pair("Bộ nhớ trong", "256 GB")
