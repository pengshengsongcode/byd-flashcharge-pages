import unittest
from datetime import date

from update_flash_connectors import latest_disclosure


VERIFIED = '<span>比亚迪汽车官方微博</span>'


def post(text, published, post_id='5367630996439715', author='比亚迪汽车'):
    """构造与新浪公开镜像结构一致的帖子样本。"""
    return (
        f'<a class="post-link" href="/news/detail/{post_id}.html"><article class="post">'
        f'<div class="uname">{author}</div><div class="time">{published} 10:00</div>'
        f'<div class="post-text">{text}</div></article></a>'
    )


class FlashConnectorTests(unittest.TestCase):
    def test_latest_exact_national_total(self):
        """选取更新的明确总数，跳过高速小计、约数和未注明日期的转述。"""
        html = VERIFIED + post('截至11月20日比亚迪闪充网络 全国累计31014个闪充枪', '2026-11-21')
        html += post('截至2026年12月2日，全国累计上线闪充枪32,500把，高速6000把', '2026-12-03', '5370000000000000')
        html += post('截至12月3日，全国高速闪充枪6,100把', '2026-12-04')
        html += post('截至12月3日，全国累计超过3.2万把闪充枪', '2026-12-04')
        html += post('全国累计35,000个闪充枪', '2026-12-04')
        html += post('截至12月4日全国累计34000个闪充枪', '2026-12-04', author='其他账号')
        self.assertEqual(latest_disclosure(html, date(2026, 12, 4)), {
            'count': 32500,
            'asOf': '2026-12-02',
            'source': 'https://www.sina.cn/news/detail/5370000000000000.html',
        })

    def test_cutoff_and_source_validation(self):
        """跨年统计保留实际年份，冲突、错误日期和非官方来源均拒绝覆盖。"""
        valid = post('截至12月31日，全国闪充枪：40,000个', '2027-01-02')
        future = post('截至1月4日，全国闪充枪45,000个', '2027-01-02')
        today = date(2027, 1, 2)
        self.assertEqual(latest_disclosure(VERIFIED + valid + future, today)['asOf'], '2026-12-31')
        with self.assertRaisesRegex(ValueError, '结构异常'):
            latest_disclosure(valid, today)
        with self.assertRaisesRegex(ValueError, '不同全国总数'):
            latest_disclosure(VERIFIED + valid + valid.replace('40,000', '41,000'), today)


if __name__ == '__main__':
    unittest.main()
