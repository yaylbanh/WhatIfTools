"""Phân tích toàn truyện: không gọi mạng thật, không sửa dữ liệu người dùng."""
import copy
import json
from unittest.mock import MagicMock, patch

from test_m0_m3 import CoSo, KICH_BAN
from whatif.buoc.phan_tich import danh_sach_loi, kiem_ke_hoach_full, phan_tich, tao_prompt_full
from whatif.kich_ban import tach_doan
from whatif.project import DuAn
from whatif.providers.llm import MockLLM, NineRouter
from whatif.config import LoiCauHinh


class TestPhanTichFull(CoSo):
    def setUp(self):
        super().setUp()
        self.ch['chung']['so_lan_thu_lai'] = 0
        self.da = DuAn.tao('full', KICH_BAN, self.ch)
        self.doan = tach_doan(self.da.kich_ban.read_text(encoding='utf-8'))
        self.prompt = tao_prompt_full(self.doan, self.ch, self.da.ten)
        self.compact = json.loads(MockLLM(self.ch).hoi(self.prompt))
        self.kq = kiem_ke_hoach_full(self.compact, self.doan, self.da.ten, yeu_cau_dao_dien=True)
        self.llm = MagicMock()
        self.llm.kiem_tra.return_value = 'test-local'
        self.llm.hoi.return_value = json.dumps(self.kq, ensure_ascii=False)
        self.factory = self.enterContext(patch('whatif.buoc.phan_tich.lay_llm', return_value=self.llm))

    def test_mot_yeu_cau_du_toan_truyen_khong_ghep_nhap_doan_cu(self):
        old = b'{"kinh_thanh": {}, "doan": {"1": []}}'
        self.da.p('phan_tich_nhap.json').write_bytes(old)
        kh = phan_tich(self.da)
        self.llm.hoi.assert_called_once()
        sent = self.llm.hoi.call_args.args[0]
        data = json.loads(sent.split('=== DU LIEU KICH BAN JSON ===', 1)[1])
        self.assertEqual([d['van_ban'] for d in data['doan']], [d['van_ban'] for d in self.doan])
        self.assertEqual({c['doan'] for c in kh['canh']}, set(range(1, 15)))
        self.assertEqual(self.da.p('phan_tich_nhap.json').read_bytes(), old)
        self.assertEqual(kh['canh'][-1]['id'], f"S{len(kh['canh']):03d}")

    def test_du_an_co_san_khong_goi_ai_khong_doi_media(self):
        original = {'canh': [{'id': 'S001', 'media': {'anh_duyet': 'kept'}, 'am_thanh': 'kept.wav'}]}
        self.da.luu(original)
        before = self.da.ke_hoach_file.read_bytes()
        self.assertEqual(phan_tich(self.da), original)
        self.factory.assert_not_called()
        self.assertEqual(self.da.ke_hoach_file.read_bytes(), before)

    def test_thieu_cat_sai_thu_tu_prompt_va_ma_tham_chieu_bi_chan(self):
        invalid = []
        a = copy.deepcopy(self.kq); a['canh'].pop(); invalid.append(a)
        a = copy.deepcopy(self.kq); a['canh'][0]['loi_doc'] += ' Tự bịa.'; invalid.append(a)
        a = copy.deepcopy(self.kq); a['canh'][0]['keyframe_prompt'] = ''; invalid.append(a)
        a = copy.deepcopy(self.kq); a['canh'][0]['motion_prompt'] = ''; invalid.append(a)
        a = copy.deepcopy(self.kq); a['canh'][0]['nhan_vat'] = ['khong_co']; invalid.append(a)
        a = copy.deepcopy(self.kq); a['canh'][0]['dao_cu'] = ['nhan_vat_chinh']; invalid.append(a)
        a = copy.deepcopy(self.kq); a['canh'].reverse(); invalid.append(a)
        a = copy.deepcopy(self.kq); a['nhan_vat'].append(a['nhan_vat'][0]); invalid.append(a)
        a = copy.deepcopy(self.kq); a['canh'][0]['doan'] = True; invalid.append(a)
        a = copy.deepcopy(self.kq); a['canh'][0]['id'] = 'S999'; invalid.append(a)
        a = copy.deepcopy(self.kq); a['canh'] = [c for c in a['canh'] if c['doan'] != 3]; invalid.append(a)
        for i, data in enumerate(invalid):
            with self.subTest(case=i), self.assertRaises(ValueError):
                kiem_ke_hoach_full(data, self.doan, 'full')

    def test_phan_tich_lai_loi_giu_nguyen_ke_hoach_cu(self):
        self.da.luu({'canh': [{'id': 'old', 'media': {'anh_duyet': 'keep'}}]})
        before = self.da.ke_hoach_file.read_bytes()
        self.llm.hoi.return_value = '{"canh":['
        with self.assertRaises(ValueError):
            phan_tich(self.da, lam_lai=True)
        self.assertEqual(self.da.ke_hoach_file.read_bytes(), before)
        self.assertFalse(self.da.p('ke_hoach_truoc_phan_tich').exists())

    def test_phan_tich_lai_hop_le_co_ban_sao_ke_hoach_cu(self):
        self.da.luu({'canh': [{'id': 'old', 'am_thanh': 'old.wav', 'media': {'anh_duyet': 'keep'}}]})
        before = self.da.ke_hoach_file.read_bytes()
        phan_tich(self.da, lam_lai=True)
        backups = list(self.da.p('ke_hoach_truoc_phan_tich').glob('*.json'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), before)
        self.assertNotEqual(self.da.ke_hoach_file.read_bytes(), before)

    def test_nhan_xong_luu_loi_chay_lai_dung_cache_khong_goi_ai(self):
        with patch.object(self.da, 'luu', side_effect=OSError('test disk failure')):
            with self.assertRaises(OSError):
                phan_tich(self.da)
        self.factory.reset_mock(); self.llm.reset_mock()
        kh = phan_tich(DuAn('full', self.ch))
        self.factory.assert_not_called()
        self.assertEqual(len(kh['canh']), len(self.kq['canh']))

    def test_doi_noi_dung_khong_dung_cache_cu(self):
        with patch.object(self.da, 'luu', side_effect=OSError('test disk failure')):
            with self.assertRaises(OSError):
                phan_tich(self.da)
        self.da.kich_ban.write_text('Đoạn 1: Mới\nMột truyện hoàn toàn khác.', encoding='utf-8')
        self.llm.hoi.side_effect = MockLLM(self.ch).hoi
        self.llm.reset_mock()
        kh = phan_tich(self.da)
        self.llm.hoi.assert_called_once()
        self.assertEqual(kh['canh'][0]['loi_doc'], 'Một truyện hoàn toàn khác.')

    def test_9router_bao_cat_dau_ra_khong_nhan_ban_thieu(self):
        result = {'choices': [{'finish_reason': 'length', 'message': {'content': '{"canh":['}}]}
        with patch('whatif.providers.llm.http_bytes', return_value=json.dumps(result).encode()):
            with self.assertRaisesRegex(LoiCauHinh, 'giới hạn đầu ra'):
                NineRouter(self.ch).hoi(self.prompt)

    def test_chi_dao_dien_xuat_giong_va_thoi_luong_duoc_luu_nguyen(self):
        self.kq['canh'][0].update(
            dien_xuat='Vai sụp, mắt nheo vì đau; Khang phía trước giữ dáng thẳng.',
            giong_doc='Giọng trầm, ngắt ngắn theo dấu chấm, không đổi người kể.',
            thoi_luong_goi_y=9)
        self.llm.hoi.return_value = json.dumps(self.kq, ensure_ascii=False)
        kh = phan_tich(self.da)
        loaded = DuAn('full', self.ch).kh
        for k in ('dien_xuat', 'giong_doc', 'thoi_luong_goi_y'):
            self.assertEqual(kh['canh'][0][k], self.kq['canh'][0][k])
            self.assertEqual(loaded['canh'][0][k], self.kq['canh'][0][k])

    def test_dau_ra_moi_thieu_chi_dao_khong_ghi_de_ke_hoach(self):
        self.da.luu({'canh': [{'id': 'old', 'media': {'video_chon': 'kept'}}]})
        before = self.da.ke_hoach_file.read_bytes()
        for field in ('dien_xuat', 'giong_doc', 'thoi_luong_goi_y'):
            with self.subTest(field=field):
                kq = copy.deepcopy(self.kq)
                del kq['canh'][0][field]
                self.llm.hoi.return_value = json.dumps(kq, ensure_ascii=False)
                with self.assertRaisesRegex(ValueError, field):
                    phan_tich(self.da, lam_lai=True)
                self.assertEqual(self.da.ke_hoach_file.read_bytes(), before)
                self.assertFalse(self.da.p('ke_hoach_truoc_phan_tich').exists())

    def test_ke_hoach_cu_duoc_nhan_nhung_truong_moi_sai_bi_chan(self):
        old = copy.deepcopy(self.kq)
        for c in old['canh']:
            for field in ('dien_xuat', 'giong_doc', 'thoi_luong_goi_y'):
                del c[field]
        loaded = kiem_ke_hoach_full(old, self.doan, 'full')
        self.assertNotIn('dien_xuat', loaded['canh'][0])
        with self.assertRaisesRegex(ValueError, 'dien_xuat'):
            kiem_ke_hoach_full(old, self.doan, 'full', yeu_cau_dao_dien=True)
        for field, value in [('dien_xuat', ''), ('dien_xuat', None), ('giong_doc', []),
                             ('giong_doc', '   '), ('thoi_luong_goi_y', True),
                             ('thoi_luong_goi_y', 4), ('thoi_luong_goi_y', 16),
                             ('thoi_luong_goi_y', 7.0), ('thoi_luong_goi_y', '7')]:
            with self.subTest(field=field, value=value):
                kq = copy.deepcopy(old)
                kq['canh'][0][field] = value
                with self.assertRaisesRegex(ValueError, field):
                    kiem_ke_hoach_full(kq, self.doan, 'full')

    def test_doi_net_ve_gui_dung_phong_cach_va_khong_tai_cache_cu(self):
        self.ch['hinh_video'] = {'phong_cach': 'Người que, nét đen mảnh, mỗi người một màu áo.'}
        self.llm.hoi.side_effect = MockLLM(self.ch).hoi
        with patch.object(self.da, 'luu', side_effect=OSError('test disk failure')):
            with self.assertRaises(OSError):
                phan_tich(self.da)
        first_prompt = self.llm.hoi.call_args.args[0]
        data = json.loads(first_prompt.split('=== DU LIEU KICH BAN JSON ===', 1)[1])
        self.assertEqual(data['phong_cach_hinh_anh'], self.ch['hinh_video']['phong_cach'])
        self.ch['hinh_video']['phong_cach'] = 'Tranh màu nước với nét bút mềm.'
        self.llm.reset_mock()
        phan_tich(DuAn('full', self.ch))
        self.llm.hoi.assert_called_once()
        new_prompt = self.llm.hoi.call_args.args[0]
        data = json.loads(new_prompt.split('=== DU LIEU KICH BAN JSON ===', 1)[1])
        self.assertEqual(data['phong_cach_hinh_anh'], self.ch['hinh_video']['phong_cach'])
        self.assertNotEqual(first_prompt, new_prompt)

    def test_ma_nguon_giu_dau_cau_va_ngoac_khong_tach_so_thap_phan(self):
        ds = [{'so': 1, 'tieu_de': 'Thử', 'van_ban': '“Chạy đi!” Bạn chạy.\nTốc độ 3.14 mét/giây. Rồi dừng…'}]
        nguon = danh_sach_loi(ds)
        self.assertEqual([x['van_ban'] for x in nguon],
                         ['“Chạy đi!”', 'Bạn chạy.', 'Tốc độ 3.14 mét/giây.', 'Rồi dừng…'])
        self.assertEqual([x['ma'] for x in nguon], [1, 2, 3, 4])
        self.assertEqual({x['doan'] for x in nguon}, {1})

    def test_pham_vi_nguon_phuc_hoi_du_nguyen_van_trong_mot_yeu_cau(self):
        self.llm.hoi.return_value = json.dumps(self.compact, ensure_ascii=False)
        self.assertNotIn('loi_doc', self.compact['canh'][0])
        kh = phan_tich(self.da)
        self.llm.hoi.assert_called_once()
        data = json.loads(self.llm.hoi.call_args.args[0].split('=== DU LIEU KICH BAN JSON ===', 1)[1])
        self.assertEqual(data['nguon_loi'], danh_sach_loi(self.doan))
        for d in self.doan:
            loi = ' '.join(c['loi_doc'] for c in kh['canh'] if c['doan'] == d['so'])
            self.assertEqual(loi.split(), d['van_ban'].split())
        self.assertEqual([c['id'] for c in kh['canh']], [f'S{i:03d}' for i in range(1, len(kh['canh']) + 1)])

    def test_pham_vi_nguon_sai_khong_duoc_che_bang_loi_doc(self):
        cases = []
        for field, value in [('loi_tu', True), ('loi_den', 1.0), ('loi_tu', 0),
                             ('loi_den', 999999), ('loi_tu', 2)]:
            kq = copy.deepcopy(self.compact); kq['canh'][0][field] = value; cases.append(kq)
        kq = copy.deepcopy(self.compact); kq['canh'][1]['loi_tu'] = 1; cases.append(kq)
        kq = copy.deepcopy(self.compact); kq['canh'].pop(); cases.append(kq)
        kq = copy.deepcopy(self.compact); del kq['canh'][0]['loi_den']; cases.append(kq)
        kq = copy.deepcopy(self.compact); kq['canh'][0]['loi_doc'] = 'Nội dung bịa.'; cases.append(kq)
        kq = copy.deepcopy(self.compact); kq['canh'][0]['doan'] = True; cases.append(kq)
        nguon = danh_sach_loi(self.doan)
        qua_doan = next(x['ma'] for x in nguon if x['doan'] != nguon[0]['doan'])
        kq = copy.deepcopy(self.compact); kq['canh'][0]['loi_den'] = qua_doan; cases.append(kq)
        for i, kq in enumerate(cases):
            with self.subTest(case=i), self.assertRaises(ValueError):
                kiem_ke_hoach_full(kq, self.doan, 'full', yeu_cau_dao_dien=True)

    def test_tu_choi_va_ke_hoach_rong_dung_khong_gui_lai(self):
        self.ch['chung']['so_lan_thu_lai'] = 2
        self.da.luu({'canh': [{'id': 'old', 'media': {'video_chon': 'keep'}}]})
        before = self.da.ke_hoach_file.read_bytes()
        for raw in ['Xin lỗi, tôi không thể xuất trọn kế hoạch cho toàn bộ truyện trong một phản hồi.',
                    '{"nhan_vat":[],"dao_cu":[],"canh":[]}', '{}']:
            with self.subTest(raw=raw), patch('whatif.util.time.sleep') as sleep:
                self.llm.hoi.reset_mock(); self.llm.hoi.return_value = raw
                with self.assertRaises(LoiCauHinh):
                    phan_tich(self.da, lam_lai=True)
                self.llm.hoi.assert_called_once(); sleep.assert_not_called()
                self.assertEqual(self.da.ke_hoach_file.read_bytes(), before)
                draft = json.loads(self.da.p('phan_tich_full.json').read_text(encoding='utf-8'))
                self.assertEqual(draft['lich_su'], [{'lan': 1, 'tra_loi': raw}])

    def test_json_hong_duoc_sua_va_giu_phan_hoi_tung_luot(self):
        self.ch['chung']['so_lan_thu_lai'] = 1
        raw1 = '{"nhan_vat":['
        raw2 = json.dumps(self.compact, ensure_ascii=False)
        self.llm.hoi.side_effect = [raw1, raw2]
        with patch('whatif.util.time.sleep'):
            kh = phan_tich(self.da)
        self.assertEqual(self.llm.hoi.call_count, 2)
        draft = json.loads(self.da.p('phan_tich_full.json').read_text(encoding='utf-8'))
        self.assertEqual(draft['tra_loi'], raw2)
        self.assertEqual([x['tra_loi'] for x in draft['lich_su']], [raw1, raw2])
        self.assertTrue(kh['canh'])

    def test_9router_refusal_dung_truoc_khi_doc_json(self):
        messages = [{'content': None, 'refusal': 'Cannot provide this output.'},
                    {'content': [{'type': 'refusal', 'refusal': 'Cannot provide this output.'}]}]
        for msg in messages:
            with self.subTest(msg=msg), patch('whatif.providers.llm.http_bytes', return_value=json.dumps(
                    {'choices': [{'finish_reason': 'stop', 'message': msg}]}).encode()):
                with self.assertRaises(LoiCauHinh):
                    NineRouter(self.ch).hoi(self.prompt)

    def test_ma_tieng_viet_duoc_chuan_hoa_cung_tham_chieu_khong_sua_dau_vao(self):
        kq = copy.deepcopy(self.kq)
        original_person = kq['nhan_vat'][0]['id']
        kq['nhan_vat'][0]['id'] = 'người_đàn_ông'
        kq['dao_cu'] = [{'id': 'xe_buýt_ho_tro', 'ten': 'Xe hỗ trợ', 'mo_ta_hinh': 'Xe buýt vàng.'}]
        for c in kq['canh']:
            c['nhan_vat'] = ['người_đàn_ông' if x == original_person else x for x in c['nhan_vat']]
        kq['canh'][0]['dao_cu'] = ['xe_buýt_ho_tro']
        before = copy.deepcopy(kq)
        kh = kiem_ke_hoach_full(kq, self.doan, 'full', yeu_cau_dao_dien=True)
        self.assertEqual(kq, before)
        self.assertEqual(kh['nhan_vat'][0]['id'], 'nguoi_dan_ong')
        self.assertEqual(kh['dao_cu'][0]['id'], 'xe_buyt_ho_tro')
        self.assertEqual(kh['canh'][0]['dao_cu'], ['xe_buyt_ho_tro'])
        self.assertTrue(all('người_đàn_ông' not in c['nhan_vat'] for c in kh['canh']))
        self.assertIn('nguoi_dan_ong', kh['canh'][0]['nhan_vat'])

    def test_ma_chuan_hoa_xung_dot_hoac_tham_chieu_khong_ro_van_bi_chan(self):
        cases = []
        base = copy.deepcopy(self.kq)
        base['dao_cu'] = [{'id': 'xe_buýt', 'ten': 'Xe', 'mo_ta_hinh': 'Xe vàng.'}]
        for ma in ['xe_buyt', 'xe_buýt']:
            kq = copy.deepcopy(base)
            kq['dao_cu'].append({'id': ma, 'ten': 'Xe khác', 'mo_ta_hinh': 'Xe đỏ.'})
            cases.append(kq)
        kq = copy.deepcopy(base)
        kq['nhan_vat'].append({'id': 'xe_buyt', 'ten': 'Người khác', 'mo_ta_hinh': 'Áo xanh.'})
        cases.append(kq)
        kq = copy.deepcopy(base); kq['canh'][0]['dao_cu'] = ['xe_khong_co']; cases.append(kq)
        kq = copy.deepcopy(base); kq['canh'][0]['nhan_vat'] = ['xe_buýt']; cases.append(kq)
        kq = copy.deepcopy(base); kq['dao_cu'][0]['id'] = '!!!'; cases.append(kq)
        for i, kq in enumerate(cases):
            with self.subTest(case=i), self.assertRaises(ValueError):
                kiem_ke_hoach_full(kq, self.doan, 'full', yeu_cau_dao_dien=True)
