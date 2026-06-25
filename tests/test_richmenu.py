from adapters.line.richmenu import CELLS, MENU_HEIGHT, MENU_WIDTH, build_menu_dict


def test_menu_has_six_areas_mapped_to_postbacks():
    d = build_menu_dict()
    assert d["size"] == {"width": MENU_WIDTH, "height": MENU_HEIGHT}
    assert len(d["areas"]) == 6
    datas = {a["action"]["data"] for a in d["areas"]}
    assert datas == {"act=start", "act=price", "act=my_orders", "act=report", "act=faq", "act=contact"}
    # 全部為 postback、且涵蓋 conversation 已支援的動作
    assert all(a["action"]["type"] == "postback" for a in d["areas"])


def test_cells_cover_grid_without_overlap():
    d = build_menu_dict()
    # 6 格面積總和 = 整張選單面積（2x3 完整鋪滿）
    area = sum(a["bounds"]["width"] * a["bounds"]["height"] for a in d["areas"])
    assert area == MENU_WIDTH * MENU_HEIGHT
    assert len(CELLS) == 6
