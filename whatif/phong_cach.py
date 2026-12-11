"""Thư viện nét vẽ và ảnh minh họa đóng gói cùng WhatIfTools.

60 mẫu được chuyển từ thư viện StoryToVideo của người dùng; bốn preset cũ
của WhatIfTools giữ nguyên prompt và dùng ảnh minh họa gần với nét vẽ.
Không nhập module hay phụ thuộc thư mục của ứng dụng nguồn khi chạy.
"""
from pathlib import Path

_THU_MUC_ANH = Path(__file__).resolve().parent / "assets" / "style_previews"

# ID ổn định; ảnh chỉ minh họa nét vẽ, không phải kết quả đảm bảo của model.
_MAU = {'nguoi_que_don_gian': {'ten': 'Người que đơn giản',
                        'nhom': 'Dễ bắt đầu',
                        'prompt': 'Hoạt hình người que 2D đơn giản: đầu tròn, tay chân là nét mảnh, thân hình gọn, '
                                  'biểu cảm khuôn mặt rõ ràng. Dùng màu áo, kiểu tóc hoặc phụ kiện đơn giản riêng '
                                  'để phân biệt từng nhân vật và giữ chúng nhất quán. Bối cảnh Việt Nam tối giản, '
                                  'ít chi tiết, màu phẳng, dễ hiểu hành động. Không ảnh chụp, không người thật, '
                                  'không dựng 3D, không chữ hay logo.',
                        'anh': 'expressive_stickman.webp'},
 'hoat_hinh_2d_don_gian': {'ten': 'Hoạt hình 2D đơn giản',
                           'nhom': 'Dễ bắt đầu',
                           'prompt': 'Hoạt hình 2D đơn giản, nhân vật cách điệu với khuôn mặt dễ nhận diện, nét '
                                     'viền rõ, hình khối gọn, màu phẳng và đổ bóng nhẹ, biểu cảm rõ ràng. Bối cảnh '
                                     'Việt Nam được vẽ đồng bộ với nhân vật. Giữ thiết kế nhân vật nhất quán. '
                                     'Không ảnh chụp, không người thật, không dựng 3D, không chữ hay logo.',
                           'anh': 'bold_outline_flat_color.webp'},
 'anime_2d': {'ten': 'Anime 2D',
              'nhom': 'Dễ bắt đầu',
              'prompt': 'Hoạt hình anime 2D với nhân vật nguyên bản, nét viền thanh rõ, màu cel-shading, biểu cảm '
                        'sinh động, bối cảnh Việt Nam vẽ tay và bố cục điện ảnh. Giữ thiết kế nhân vật nhất quán. '
                        'Không ảnh chụp, không người thật, không dựng 3D, không chữ hay logo.',
              'anh': 'anime_mau_nuoc.webp'},
 'truyen_tranh': {'ten': 'Truyện tranh',
                  'nhom': 'Dễ bắt đầu',
                  'prompt': 'Minh họa truyện tranh màu, nhân vật cách điệu nguyên bản, đường nét mực rõ và dứt '
                            'khoát, mảng màu gọn, bóng đổ tương phản, biểu cảm dễ đọc, bối cảnh Việt Nam đồng bộ. '
                            'Một khung hình liền mạch, không chia ô truyện. Giữ nhân vật nhất quán. Không ảnh '
                            'chụp, không người thật, không dựng 3D, không chữ, bong bóng thoại hay logo.',
                  'anh': 'comic_my.webp'},
 'manhua': {'ten': 'Truyện tranh 2D Trung Quốc (manhua)',
            'nhom': 'Truyện tranh & điện ảnh',
            'prompt': 'PHONG CÁCH: tranh minh họa truyện tranh 2D Trung Quốc (manhua ngôn tình hiện đại), giống '
                      'một khung truyện màu full-page chất lượng cao trên các nền tảng manhua Trung Quốc. KHÔNG '
                      'phải ảnh chụp, không 3D, không chibi, không phong cách phương Tây. Nét line art mảnh, sắc '
                      'sảo, đều tay. Tô màu kỹ thuật số mềm mại, đổ bóng cel-shading kết hợp chuyển màu gradient '
                      'mịn. Nhân vật đẹp theo chuẩn manhua: mắt to sâu, mống mắt nhiều lớp màu có điểm sáng phản '
                      'chiếu long lanh, mi dài cong, mũi nhỏ thon, môi mọng, cằm V-line, da trắng mịn ửng hồng ở '
                      'má. Tóc vẽ từng lọn mềm mại với dải sáng bóng mượt. Trang phục có nếp vải rõ ràng, chất '
                      'liệu thể hiện được. Hậu cảnh vẽ chi tiết, phối cảnh chuẩn, có chiều sâu. Ánh sáng điện ảnh '
                      'có hướng rõ ràng, tia sáng, bokeh tròn và hạt bụi lấp lánh trong không khí. Không có chữ, '
                      'không khung truyện, không bong bóng thoại.',
            'anh': 'manhua.webp'},
 'photo': {'ten': 'Ảnh chụp điện ảnh bán thực',
           'nhom': 'Truyện tranh & điện ảnh',
           'prompt': 'PHONG CÁCH: ẢNH CHỤP THẬT, không phải tranh vẽ, không hoạt hình, không 3D. Ảnh điện ảnh chụp '
                     'bằng máy ảnh full-frame ống kính 85mm, ánh sáng vàng ấm tự nhiên, hậu cảnh xóa phông mềm, '
                     'màu phim ấm nhẹ, da người thật có lỗ chân lông tự nhiên, chi tiết sắc nét. Không có chữ.',
           'anh': 'photo.webp'},
 'ballpoint_notebook': {'ten': 'Bút bi trên sổ tay',
                        'nhom': 'Vẽ tay',
                        'prompt': 'PHONG CÁCH: tranh vẽ bằng bút bi xanh trên giấy sổ tay màu kem, nét gạch đan '
                                  '(crosshatch) đổ bóng, nét tay tự nhiên hơi run, chỉ một màu mực xanh dương. Giữ '
                                  'đúng phong cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. '
                                  'Không có chữ, không khung truyện, không bong bóng thoại, không logo.',
                        'anh': 'ballpoint_notebook.webp'},
 'blind_contour': {'ten': 'Nét liền mù (blind contour)',
                   'nhom': 'Vẽ tay',
                   'prompt': 'PHONG CÁCH: tranh vẽ một nét liền mảnh màu xám đậm kiểu blind contour, tỉ lệ hơi méo '
                             'ngộ nghĩnh, không tô màu, nền giấy trắng ngà. Giữ đúng phong cách này trong mọi '
                             'khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, không '
                             'bong bóng thoại, không logo.',
                   'anh': 'blind_contour.webp'},
 'childlike_scribble': {'ten': 'Bút sáp trẻ con',
                        'nhom': 'Vẽ tay',
                        'prompt': 'PHONG CÁCH: tranh như trẻ em vẽ bằng bút sáp và bút chì màu, nét nguệch ngoạc '
                                  'vui tươi, tô màu lem ra ngoài, nhân vật đầu to mặt tròn, màu tươi đỏ vàng xanh, '
                                  'nền giấy trắng. Giữ đúng phong cách này trong mọi khung hình, nhân vật nhất '
                                  'quán giữa các ảnh. Không có chữ, không khung truyện, không bong bóng thoại, '
                                  'không logo.',
                        'anh': 'childlike_scribble.webp'},
 'clean_ink_outline': {'ten': 'Mực đen nét sạch',
                       'nhom': 'Vẽ tay',
                       'prompt': 'PHONG CÁCH: tranh minh họa mực đen nét sạch, chi tiết vừa phải, đổ bóng bằng nét '
                                 'gạch mảnh, không tô màu, nền trắng. Giữ đúng phong cách này trong mọi khung '
                                 'hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, không '
                                 'bong bóng thoại, không logo.',
                       'anh': 'clean_ink_outline.webp'},
 'continuous_line': {'ten': 'Một nét liền nhiều màu',
                     'nhom': 'Vẽ tay',
                     'prompt': 'PHONG CÁCH: tranh vẽ bằng một nét liền mảnh duy nhất đổi màu dần (vàng cam, xanh '
                               'lá, xanh dương), tối giản, thanh thoát, nền kem nhạt. Giữ đúng phong cách này '
                               'trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung '
                               'truyện, không bong bóng thoại, không logo.',
                     'anh': 'continuous_line.webp'},
 'dry_brush_ink': {'ten': 'Mực tàu bút lông khô',
                   'nhom': 'Vẽ tay',
                   'prompt': 'PHONG CÁCH: tranh thủy mặc mực tàu bút lông khô, nét đậm nhạt phóng khoáng, loang '
                             'mực, khoảng trống nhiều, chỉ điểm một mặt trời màu đỏ son, nền giấy dó trắng ngà. '
                             'Giữ đúng phong cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không '
                             'có chữ, không khung truyện, không bong bóng thoại, không logo.',
                   'anh': 'dry_brush_ink.webp'},
 'editorial_line_art': {'ten': 'Line art tạp chí',
                        'nhom': 'Vẽ tay',
                        'prompt': 'PHONG CÁCH: tranh line art kiểu minh họa báo chí, nét đen mảnh gọn, điểm vài '
                                  'mảng màu cam nâu nhỏ, bố cục thoáng, nền trắng ngà. Giữ đúng phong cách này '
                                  'trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không '
                                  'khung truyện, không bong bóng thoại, không logo.',
                        'anh': 'editorial_line_art.webp'},
 'felt_tip_marker': {'ten': 'Bút dạ màu',
                     'nhom': 'Vẽ tay',
                     'prompt': 'PHONG CÁCH: tranh vẽ bằng bút dạ (felt-tip marker) màu tươi, nét viền đen, tô màu '
                               'thấy rõ vệt bút, hơi lem, vui nhộn, nền trắng. Giữ đúng phong cách này trong mọi '
                               'khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, '
                               'không bong bóng thoại, không logo.',
                     'anh': 'felt_tip_marker.webp'},
 'napkin_doodle': {'ten': 'Vẽ nguệch ngoạc trên khăn giấy',
                   'nhom': 'Vẽ tay',
                   'prompt': 'PHONG CÁCH: tranh doodle bút bi đen nhanh tay trên giấy, nét đơn giản ngộ nghĩnh, '
                             'điểm vài chi tiết bút đỏ, nền giấy trắng ngà. Giữ đúng phong cách này trong mọi '
                             'khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, không '
                             'bong bóng thoại, không logo.',
                   'anh': 'napkin_doodle.webp'},
 'oversketched_pencil': {'ten': 'Phác thảo bút chì',
                         'nhom': 'Vẽ tay',
                         'prompt': 'PHONG CÁCH: tranh phác thảo bút chì than, nhiều nét dựng hình chồng lên nhau, '
                                   'đổ bóng mềm, tông xám, nền giấy vẽ trắng ngà. Giữ đúng phong cách này trong '
                                   'mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung '
                                   'truyện, không bong bóng thoại, không logo.',
                         'anh': 'oversketched_pencil.webp'},
 'scratchy_ink': {'ten': 'Mực cào gai góc',
                  'nhom': 'Vẽ tay',
                  'prompt': 'PHONG CÁCH: tranh mực đen nét cào gai góc, gạch đậm mạnh tay, tương phản cao, điểm '
                            'vài vệt màu đỏ cam, nền trắng. Giữ đúng phong cách này trong mọi khung hình, nhân vật '
                            'nhất quán giữa các ảnh. Không có chữ, không khung truyện, không bong bóng thoại, '
                            'không logo.',
                  'anh': 'scratchy_ink.webp'},
 'storyboard_marker': {'ten': 'Storyboard bút marker xám',
                       'nhom': 'Vẽ tay',
                       'prompt': 'PHONG CÁCH: tranh storyboard điện ảnh vẽ bằng bút marker xám nhiều sắc độ, viền '
                                 'mực đen, đổ bóng nhanh, cảm giác phác cảnh phim, nền trắng. Giữ đúng phong cách '
                                 'này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không '
                                 'khung truyện, không bong bóng thoại, không logo.',
                       'anh': 'storyboard_marker.webp'},
 'bold_outline_flat_color': {'ten': 'Viền đậm màu phẳng',
                             'nhom': 'Phẳng & vector',
                             'prompt': 'PHONG CÁCH: tranh hoạt hình viền đen đậm, tô màu phẳng rực rỡ, bầu trời '
                                       'xanh dương, nhân vật mắt to dễ thương, không đổ bóng phức tạp. Giữ đúng '
                                       'phong cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. '
                                       'Không có chữ, không khung truyện, không bong bóng thoại, không logo.',
                             'anh': 'bold_outline_flat_color.webp'},
 'flat_gouache': {'ten': 'Gouache phẳng',
                  'nhom': 'Phẳng & vector',
                  'prompt': 'PHONG CÁCH: tranh màu gouache phẳng, mảng màu mềm có vân giấy, tông ấm đất (vàng, '
                            'cam, xanh rêu, xanh dương), hình khối đơn giản, phong cách sách tranh. Giữ đúng phong '
                            'cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không '
                            'khung truyện, không bong bóng thoại, không logo.',
                  'anh': 'flat_gouache.webp'},
 'geometric_flat_vector': {'ten': 'Vector hình học',
                           'nhom': 'Phẳng & vector',
                           'prompt': 'PHONG CÁCH: tranh vector phẳng hình học, mảng màu sạch, nhân vật đơn giản '
                                     'không chi tiết mặt, màu tươi xanh lá, xanh dương, cam. Giữ đúng phong cách '
                                     'này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, '
                                     'không khung truyện, không bong bóng thoại, không logo.',
                           'anh': 'geometric_flat_vector.webp'},
 'midcentury_upa': {'ten': 'Hoạt hình giữa thế kỷ (UPA)',
                    'nhom': 'Phẳng & vector',
                    'prompt': 'PHONG CÁCH: tranh hoạt hình phong cách thập niên 1950 (UPA, mid-century), hình khối '
                              'góc cạnh cách điệu, nhân vật dáng thon dài, màu ngả cũ (cam đất, xanh ngọc, kem), '
                              'vân giấy. Giữ đúng phong cách này trong mọi khung hình, nhân vật nhất quán giữa các '
                              'ảnh. Không có chữ, không khung truyện, không bong bóng thoại, không logo.',
                    'anh': 'midcentury_upa.webp'},
 'minimal_flat_vector': {'ten': 'Vector tối giản',
                         'nhom': 'Phẳng & vector',
                         'prompt': 'PHONG CÁCH: tranh vector phẳng tối giản, rất ít chi tiết, màu nguyên bản bão '
                                   'hòa (xanh dương trời, vàng, đỏ cam, xanh lá), không viền. Giữ đúng phong cách '
                                   'này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không '
                                   'khung truyện, không bong bóng thoại, không logo.',
                         'anh': 'minimal_flat_vector.webp'},
 'pastel_flat_illustration': {'ten': 'Phẳng màu pastel',
                              'nhom': 'Phẳng & vector',
                              'prompt': 'PHONG CÁCH: tranh minh họa phẳng màu pastel dịu (hồng, tím nhạt, xanh '
                                        'mint, kem), hình khối mềm mại, nhẹ nhàng, có hạt sần nhẹ. Giữ đúng phong '
                                        'cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có '
                                        'chữ, không khung truyện, không bong bóng thoại, không logo.',
                              'anh': 'pastel_flat_illustration.webp'},
 'quirky_editorial_character': {'ten': 'Nhân vật tạp chí ngộ nghĩnh',
                                'nhom': 'Phẳng & vector',
                                'prompt': 'PHONG CÁCH: tranh minh họa tạp chí, nhân vật dáng dài ngộ nghĩnh, mảng '
                                          'màu phẳng ít màu (đỏ, đen, vàng nhạt), nền kem có vân giấy. Giữ đúng '
                                          'phong cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. '
                                          'Không có chữ, không khung truyện, không bong bóng thoại, không logo.',
                                'anh': 'quirky_editorial_character.webp'},
 'retro_geometric_cartoon': {'ten': 'Hoạt hình retro hình học',
                             'nhom': 'Phẳng & vector',
                             'prompt': 'PHONG CÁCH: tranh hoạt hình retro hình học, hoa văn trang trí, màu đậm '
                                       'cam, xanh ngọc, vàng, đỏ, có vân giấy cũ. Giữ đúng phong cách này trong '
                                       'mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung '
                                       'truyện, không bong bóng thoại, không logo.',
                             'anh': 'retro_geometric_cartoon.webp'},
 'rounded_flat_vector': {'ten': 'Vector bo tròn dễ thương',
                         'nhom': 'Phẳng & vector',
                         'prompt': 'PHONG CÁCH: tranh vector phẳng bo tròn mềm mại, nhân vật dễ thương đầu to, màu '
                                   'tươi ấm, đổ bóng nhẹ. Giữ đúng phong cách này trong mọi khung hình, nhân vật '
                                   'nhất quán giữa các ảnh. Không có chữ, không khung truyện, không bong bóng '
                                   'thoại, không logo.',
                         'anh': 'rounded_flat_vector.webp'},
 'wobbly_flat_fill': {'ten': 'Nét run tô phẳng',
                      'nhom': 'Phẳng & vector',
                      'prompt': 'PHONG CÁCH: tranh nét viền run tay ngộ nghĩnh, tô màu phẳng hơi lệch khỏi nét, '
                                'màu tươi đỏ, xanh dương, xanh lá, nền vàng kem. Giữ đúng phong cách này trong mọi '
                                'khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, '
                                'không bong bóng thoại, không logo.',
                      'anh': 'wobbly_flat_fill.webp'},
 'naive_wonky_illustration': {'ten': 'Ngây ngô xiêu vẹo',
                              'nhom': 'Phẳng & vector',
                              'prompt': 'PHONG CÁCH: tranh phong cách ngây ngô (naive art) hình dáng xiêu vẹo đáng '
                                        'yêu, màu phẳng tươi, mặt trời có mặt cười, nét viền mảnh. Giữ đúng phong '
                                        'cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có '
                                        'chữ, không khung truyện, không bong bóng thoại, không logo.',
                              'anh': 'naive_wonky_illustration.webp'},
 'naive_paper_collage': {'ten': 'Giấy cắt dán ngây ngô',
                         'nhom': 'Cắt dán',
                         'prompt': 'PHONG CÁCH: tranh cắt dán giấy màu, thấy rõ vân giấy và mép cắt, mảng màu tươi '
                                   'vàng đỏ xanh, phong cách ngây ngô ấm áp. Giữ đúng phong cách này trong mọi '
                                   'khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, '
                                   'không bong bóng thoại, không logo.',
                         'anh': 'naive_paper_collage.webp'},
 'torn_paper_zine_collage': {'ten': 'Cắt dán giấy xé kiểu zine',
                             'nhom': 'Cắt dán',
                             'prompt': 'PHONG CÁCH: tranh cắt dán giấy xé kiểu tạp chí zine, mép giấy xé, mảng in '
                                       'lụa sần, màu cam đỏ, xanh dương đậm, đen, nền kem. Giữ đúng phong cách này '
                                       'trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không '
                                       'khung truyện, không bong bóng thoại, không logo.',
                             'anh': 'torn_paper_zine_collage.webp'},
 'expressive_stickman': {'ten': 'Người que biểu cảm',
                         'nhom': 'Bảng trắng & người que',
                         'prompt': 'PHONG CÁCH: tranh người que (stickman) nét đen đơn giản nhưng biểu cảm rõ, đầu '
                                   'tròn, có chi tiết đồ vật, nền trắng, điểm màu vàng nhạt. Giữ đúng phong cách '
                                   'này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không '
                                   'khung truyện, không bong bóng thoại, không logo.',
                         'anh': 'expressive_stickman.webp'},
 'stickman_colored_props': {'ten': 'Người que + đồ vật có màu',
                            'nhom': 'Bảng trắng & người que',
                            'prompt': 'PHONG CÁCH: tranh người que nét đen trên nền trắng, chỉ đồ vật quan trọng '
                                      'được tô màu (xanh dương, vàng, xanh lá), phong cách giải thích dễ hiểu. Giữ '
                                      'đúng phong cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. '
                                      'Không có chữ, không khung truyện, không bong bóng thoại, không logo.',
                            'anh': 'stickman_colored_props.webp'},
 'thin_white_line_stickman': {'ten': 'Người que nét trắng nền đen',
                              'nhom': 'Bảng trắng & người que',
                              'prompt': 'PHONG CÁCH: tranh người que nét trắng mảnh trên nền đen, tối giản, sơ đồ '
                                        'kết nối, cảm giác công nghệ. Giữ đúng phong cách này trong mọi khung '
                                        'hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, '
                                        'không bong bóng thoại, không logo.',
                              'anh': 'thin_white_line_stickman.webp'},
 'whiteboard_doodle_clean': {'ten': 'Bảng trắng doodle sạch',
                             'nhom': 'Bảng trắng & người que',
                             'prompt': 'PHONG CÁCH: tranh vẽ bảng trắng bằng bút marker đen nét sạch, nhân vật '
                                       'hoạt hình đơn giản, không tô màu, nền trắng. Giữ đúng phong cách này trong '
                                       'mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung '
                                       'truyện, không bong bóng thoại, không logo.',
                             'anh': 'whiteboard_doodle_clean.webp'},
 'whiteboard_flat_accent': {'ten': 'Bảng trắng điểm màu',
                            'nhom': 'Bảng trắng & người que',
                            'prompt': 'PHONG CÁCH: tranh vẽ bảng trắng nét đen, tô điểm vài mảng màu phẳng (đỏ '
                                      'cam, xanh ngọc), nền trắng. Giữ đúng phong cách này trong mọi khung hình, '
                                      'nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, không '
                                      'bong bóng thoại, không logo.',
                            'anh': 'whiteboard_flat_accent.webp'},
 'whiteboard_marker_bold': {'ten': 'Bảng trắng marker đậm',
                            'nhom': 'Bảng trắng & người que',
                            'prompt': 'PHONG CÁCH: tranh vẽ bảng trắng bằng bút marker đen rất đậm, nét dày tròn, '
                                      'mạnh mẽ, đơn giản, nền trắng. Giữ đúng phong cách này trong mọi khung hình, '
                                      'nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, không '
                                      'bong bóng thoại, không logo.',
                            'anh': 'whiteboard_marker_bold.webp'},
 'whiteboard_stickman': {'ten': 'Bảng trắng người que',
                         'nhom': 'Bảng trắng & người que',
                         'prompt': 'PHONG CÁCH: tranh vẽ bảng trắng người que nét đen mảnh, tối giản, nền trắng. '
                                   'Giữ đúng phong cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. '
                                   'Không có chữ, không khung truyện, không bong bóng thoại, không logo.',
                         'anh': 'whiteboard_stickman.webp'},
 'monoline_explainer': {'ten': 'Monoline giải thích',
                        'nhom': 'Bảng trắng & người que',
                        'prompt': 'PHONG CÁCH: tranh nét đơn (monoline) đen đều nét, phong cách video giải thích, '
                                  'tối giản, nền trắng. Giữ đúng phong cách này trong mọi khung hình, nhân vật '
                                  'nhất quán giữa các ảnh. Không có chữ, không khung truyện, không bong bóng '
                                  'thoại, không logo.',
                        'anh': 'monoline_explainer.webp'},
 'outline_icon_story': {'ten': 'Biểu tượng nét xanh navy',
                        'nhom': 'Bảng trắng & người que',
                        'prompt': 'PHONG CÁCH: tranh nét viền màu xanh navy đều nét kiểu biểu tượng (icon), điểm '
                                  'màu vàng, tối giản, nền trắng. Giữ đúng phong cách này trong mọi khung hình, '
                                  'nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, không bong '
                                  'bóng thoại, không logo.',
                        'anh': 'outline_icon_story.webp'},
 'pictogram_iso': {'ten': 'Biểu tượng pictogram',
                   'nhom': 'Bảng trắng & người que',
                   'prompt': 'PHONG CÁCH: tranh kiểu pictogram ISO, người hình khối đơn giản màu xanh navy, mảng '
                             'màu phẳng tối giản, nền kem. Giữ đúng phong cách này trong mọi khung hình, nhân vật '
                             'nhất quán giữa các ảnh. Không có chữ, không khung truyện, không bong bóng thoại, '
                             'không logo.',
                   'anh': 'pictogram_iso.webp'},
 'coloring_book_clean': {'ten': 'Tranh tô màu',
                         'nhom': 'Bảng trắng & người que',
                         'prompt': 'PHONG CÁCH: tranh kiểu sách tô màu, chỉ nét viền đen sạch dày đều, không tô '
                                   'màu, nền trắng. Giữ đúng phong cách này trong mọi khung hình, nhân vật nhất '
                                   'quán giữa các ảnh. Không có chữ, không khung truyện, không bong bóng thoại, '
                                   'không logo.',
                         'anh': 'coloring_book_clean.webp'},
 'concept_diagram_clean': {'ten': 'Sơ đồ khái niệm',
                           'nhom': 'Sơ đồ & giải thích',
                           'prompt': 'PHONG CÁCH: tranh minh họa kiểu sơ đồ khái niệm, hình phẳng đơn giản màu '
                                     'xanh navy, xanh lá, vàng, nền trắng. Giữ đúng phong cách này trong mọi khung '
                                     'hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, '
                                     'không bong bóng thoại, không logo.',
                           'anh': 'concept_diagram_clean.webp'},
 'cutaway_diagram_clean': {'ten': 'Mặt cắt kỹ thuật',
                           'nhom': 'Sơ đồ & giải thích',
                           'prompt': 'PHONG CÁCH: tranh minh họa mặt cắt (cutaway) cho thấy bên trong vật thể, nét '
                                     'sạch, màu phẳng xanh dương, nền trắng. Giữ đúng phong cách này trong mọi '
                                     'khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung '
                                     'truyện, không bong bóng thoại, không logo.',
                           'anh': 'cutaway_diagram_clean.webp'},
 'ikea_exploded_view': {'ten': 'Bản vẽ tách lớp kiểu IKEA',
                        'nhom': 'Sơ đồ & giải thích',
                        'prompt': 'PHONG CÁCH: tranh bản vẽ tách lớp (exploded view) kiểu hướng dẫn lắp ráp, góc '
                                  'nhìn isometric, đường nét kỹ thuật, nền giấy kem có lưới. Giữ đúng phong cách '
                                  'này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không '
                                  'khung truyện, không bong bóng thoại, không logo.',
                        'anh': 'ikea_exploded_view.webp'},
 'simple_infographic_white': {'ten': 'Infographic nền trắng',
                              'nhom': 'Sơ đồ & giải thích',
                              'prompt': 'PHONG CÁCH: tranh infographic phẳng nền trắng, màu xanh dương đậm, xanh '
                                        'lá, cam, hình khối gọn gàng. Giữ đúng phong cách này trong mọi khung '
                                        'hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, '
                                        'không bong bóng thoại, không logo.',
                              'anh': 'simple_infographic_white.webp'},
 'technical_explainer_line_art': {'ten': 'Line art kỹ thuật',
                                  'nhom': 'Sơ đồ & giải thích',
                                  'prompt': 'PHONG CÁCH: tranh line art kỹ thuật nét xám mảnh chính xác, điểm màu '
                                            'xanh dương nhẹ, nền trắng. Giữ đúng phong cách này trong mọi khung '
                                            'hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung '
                                            'truyện, không bong bóng thoại, không logo.',
                                  'anh': 'technical_explainer_line_art.webp'},
 'webtoon_han': {'ten': 'Webtoon Hàn Quốc',
                 'nhom': 'Truyện tranh & điện ảnh',
                 'prompt': 'PHONG CÁCH: tranh webtoon Hàn Quốc (manhwa) màu kỹ thuật số sáng sạch, nét mảnh, da '
                           'mịn, ánh sáng mềm, nhân vật đẹp hiện đại, hậu cảnh chi tiết hơi mờ. Giữ đúng phong '
                           'cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không '
                           'khung truyện, không bong bóng thoại, không logo.',
                 'anh': 'webtoon_han.webp'},
 'anime_mau_nuoc': {'ten': 'Anime nền màu nước',
                    'nhom': 'Truyện tranh & điện ảnh',
                    'prompt': 'PHONG CÁCH: tranh hoạt hình anime Nhật Bản cel-shading, nền vẽ tay màu nước giàu '
                              'chi tiết, bầu trời mây trắng, ánh sáng ấm, cảm giác hoài niệm dịu dàng. Giữ đúng '
                              'phong cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, '
                              'không khung truyện, không bong bóng thoại, không logo.',
                    'anh': 'anime_mau_nuoc.webp'},
 'co_trang_trung_quoc': {'ten': 'Cổ trang Trung Quốc',
                         'nhom': 'Truyện tranh & điện ảnh',
                         'prompt': 'PHONG CÁCH: tranh minh họa cổ trang Trung Quốc (tiên hiệp, cung đấu), y phục '
                                   'cổ lụa là bay bổng, kiến trúc cung điện mái cong, kết hợp nét thủy mặc và màu '
                                   'kỹ thuật số lộng lẫy, tông đỏ son, vàng kim, ngọc bích. Giữ đúng phong cách '
                                   'này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không '
                                   'khung truyện, không bong bóng thoại, không logo.',
                         'anh': 'co_trang_trung_quoc.webp'},
 'ngon_tinh_mau_nuoc': {'ten': 'Ngôn tình màu nước',
                        'nhom': 'Truyện tranh & điện ảnh',
                        'prompt': 'PHONG CÁCH: tranh màu nước ngôn tình lãng mạn, mảng màu loang mềm, tông hồng '
                                  'đào, xanh nhạt, kem, ánh sáng mơ màng, nhân vật đẹp thanh tú. Giữ đúng phong '
                                  'cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, '
                                  'không khung truyện, không bong bóng thoại, không logo.',
                        'anh': 'ngon_tinh_mau_nuoc.webp'},
 'kinh_di_huyen_bi': {'ten': 'Kinh dị, huyền bí',
                      'nhom': 'Truyện tranh & điện ảnh',
                      'prompt': 'PHONG CÁCH: tranh minh họa kinh dị huyền bí, ánh sáng tối tương phản mạnh, sương '
                                'mù, tông xanh lạnh và đỏ thẫm, bóng đổ dài, không khí rùng rợn, không máu me trực '
                                'diện. Giữ đúng phong cách này trong mọi khung hình, nhân vật nhất quán giữa các '
                                'ảnh. Không có chữ, không khung truyện, không bong bóng thoại, không logo.',
                      'anh': 'kinh_di_huyen_bi.webp'},
 'trinh_tham_noir': {'ten': 'Trinh thám noir',
                     'nhom': 'Truyện tranh & điện ảnh',
                     'prompt': 'PHONG CÁCH: tranh noir trinh thám đen trắng tương phản cao, bóng đổ gắt qua rèm '
                               'cửa, mưa đêm, đèn đường, chỉ điểm một màu đỏ. Giữ đúng phong cách này trong mọi '
                               'khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, '
                               'không bong bóng thoại, không logo.',
                     'anh': 'trinh_tham_noir.webp'},
 'hoat_hinh_3d': {'ten': 'Hoạt hình 3D điện ảnh',
                  'nhom': 'Truyện tranh & điện ảnh',
                  'prompt': 'PHONG CÁCH: tranh hoạt hình 3D kiểu phim chiếu rạp, nhân vật mắt to biểu cảm, chất '
                            'liệu mềm, ánh sáng điện ảnh ấm, hậu cảnh chi tiết có chiều sâu. Giữ đúng phong cách '
                            'này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung '
                            'truyện, không bong bóng thoại, không logo.',
                  'anh': 'hoat_hinh_3d.webp'},
 'comic_my': {'ten': 'Truyện tranh Mỹ',
              'nhom': 'Truyện tranh & điện ảnh',
              'prompt': 'PHONG CÁCH: tranh truyện tranh Mỹ (comic) nét mực đậm, đổ bóng đen mạnh, chấm halftone, '
                        'màu bão hòa, góc máy kịch tính. Giữ đúng phong cách này trong mọi khung hình, nhân vật '
                        'nhất quán giữa các ảnh. Không có chữ, không khung truyện, không bong bóng thoại, không '
                        'logo.',
              'anh': 'comic_my.webp'},
 'son_dau_co_dien': {'ten': 'Sơn dầu cổ điển',
                     'nhom': 'Truyện tranh & điện ảnh',
                     'prompt': 'PHONG CÁCH: tranh sơn dầu cổ điển, nét cọ thấy rõ, ánh sáng kiểu Rembrandt, tông '
                               'ấm nâu vàng, chiều sâu điện ảnh. Giữ đúng phong cách này trong mọi khung hình, '
                               'nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, không bong bóng '
                               'thoại, không logo.',
                     'anh': 'son_dau_co_dien.webp'},
 'sach_thieu_nhi': {'ten': 'Sách tranh thiếu nhi',
                    'nhom': 'Truyện tranh & điện ảnh',
                    'prompt': 'PHONG CÁCH: tranh minh họa sách thiếu nhi màu nước và chì màu, hình khối tròn trịa '
                              'dễ thương, màu tươi ấm, không khí ấm áp. Giữ đúng phong cách này trong mọi khung '
                              'hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, không bong '
                              'bóng thoại, không logo.',
                    'anh': 'sach_thieu_nhi.webp'},
 'dan_gian_viet': {'ten': 'Tranh dân gian Việt',
                   'nhom': 'Truyện tranh & điện ảnh',
                   'prompt': 'PHONG CÁCH: tranh dân gian Việt Nam kiểu khắc gỗ Đông Hồ, nét viền đen dày, màu tự '
                             'nhiên (đỏ son, vàng hoè, xanh chàm) trên nền giấy điệp ánh vỏ sò. Giữ đúng phong '
                             'cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không '
                             'khung truyện, không bong bóng thoại, không logo.',
                   'anh': 'dan_gian_viet.webp'},
 'pixel_art': {'ten': 'Pixel art',
               'nhom': 'Truyện tranh & điện ảnh',
               'prompt': 'PHONG CÁCH: tranh pixel art kiểu game cổ điển 16-bit, khối điểm ảnh rõ, bảng màu giới '
                         'hạn tươi, ánh sáng đơn giản. Giữ đúng phong cách này trong mọi khung hình, nhân vật nhất '
                         'quán giữa các ảnh. Không có chữ, không khung truyện, không bong bóng thoại, không logo.',
               'anh': 'pixel_art.webp'},
 'review_dien_anh': {'ten': 'Review: khung phim điện ảnh',
                     'nhom': 'Review & tóm tắt',
                     'prompt': 'PHONG CÁCH: khung hình điện ảnh bán thực tế như ảnh still của phim, ống kính '
                               'anamorphic, ánh sáng tương phản, màu phim teal-orange, độ sâu trường ảnh nông, tỉ '
                               'lệ khung rộng. Giữ đúng phong cách này trong mọi khung hình, nhân vật nhất quán '
                               'giữa các ảnh. Không có chữ, không khung truyện, không bong bóng thoại, không logo.',
                     'anh': 'review_dien_anh.webp'},
 'review_poster': {'ten': 'Review: poster phim',
                   'nhom': 'Review & tóm tắt',
                   'prompt': 'PHONG CÁCH: tranh kiểu poster phim kịch tính, nhân vật chính lớn ở tiền cảnh, hậu '
                             'cảnh gợi cốt truyện, ánh sáng viền, tông màu đậm, bố cục trung tâm (không chữ). Giữ '
                             'đúng phong cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. Không có '
                             'chữ, không khung truyện, không bong bóng thoại, không logo.',
                   'anh': 'review_poster.webp'},
 'review_bien_hoa': {'ten': 'Review: biếm họa hài',
                     'nhom': 'Review & tóm tắt',
                     'prompt': 'PHONG CÁCH: tranh biếm họa hài hước, nhân vật đầu to biểu cảm phóng đại, nét mực '
                               'năng động, màu phẳng tươi, hợp kể chuyện vui. Giữ đúng phong cách này trong mọi '
                               'khung hình, nhân vật nhất quán giữa các ảnh. Không có chữ, không khung truyện, '
                               'không bong bóng thoại, không logo.',
                     'anh': 'review_bien_hoa.webp'},
 'review_infographic_dong': {'ten': 'Review: infographic kể chuyện',
                             'nhom': 'Review & tóm tắt',
                             'prompt': 'PHONG CÁCH: tranh minh họa phẳng kiểu infographic kể chuyện, nhân vật đơn '
                                       'giản, biểu tượng rõ ràng, màu nhận diện nổi (cam, xanh navy, vàng), nền '
                                       'sạch. Giữ đúng phong cách này trong mọi khung hình, nhân vật nhất quán '
                                       'giữa các ảnh. Không có chữ, không khung truyện, không bong bóng thoại, '
                                       'không logo.',
                             'anh': 'review_infographic_dong.webp'},
 'review_truyen_tranh_den_trang': {'ten': 'Review: manga đen trắng',
                                   'nhom': 'Review & tóm tắt',
                                   'prompt': 'PHONG CÁCH: tranh manga đen trắng, nét mực sắc, screentone chấm, '
                                             'đường tốc độ, biểu cảm mạnh, khung hình kịch tính. Giữ đúng phong '
                                             'cách này trong mọi khung hình, nhân vật nhất quán giữa các ảnh. '
                                             'Không có chữ, không khung truyện, không bong bóng thoại, không logo.',
                                   'anh': 'review_truyen_tranh_den_trang.webp'}}

PHONG_CACH = {
    ma: {**mau, "anh": _THU_MUC_ANH / mau["anh"]}
    for ma, mau in _MAU.items()
}
NET_VE = {mau["ten"]: mau["prompt"] for mau in PHONG_CACH.values()}
