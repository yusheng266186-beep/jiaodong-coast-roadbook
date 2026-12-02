"""Render this trip's editorial layout from the skill's validated itinerary."""

from base64 import b64encode
from copy import deepcopy
import json
from pathlib import PurePosixPath
import re
from string import Template
from urllib.parse import parse_qsl, urlencode, urlsplit

from model import event_time, group_day_items, item_start, return_plan_values
from render import clock_face, external_links, item_clocks, json_for_script, paragraph, quoted


CITIES = (
    ("青岛", "中山路", 3, 1, 3, "story-d2-bridge", "qd-hotel"),
    ("威海", "韩乐坊", 2, 4, 5, "story-d4-xingfu", "wh-hotel"),
    ("烟台", "芝罘", 2, 6, 8, "story-d7-visit", "yt-hotel"),
)
DAY_INDEX_LABELS = {
    "浮山湾夜色": "浮山湾",
    "乘船上刘公岛": "刘公岛",
    "烟台开埠老街": "烟台老街",
    "登临蓬莱阁": "蓬莱阁",
}
DAY_ART = (
    ("zhongshan", "qingdao", "zhongshan"),
    ("oldtown", "qingdao", "zhongshan"),
    ("fushan", "qingdao", "may4"),
    ("weihai", "weihai", "xingfu"),
    ("harbor", "weihai", "liugong-pier"),
    ("lighthouse", "yantai", "yt-hill"),
    ("yantai", "penglai", "penglai"),
    ("airport", "yantai", "ynt"),
)
DAY_DECISIONS = (
    ("出发前先锁回程", "d1-airport", "看机场集合和进站"),
    ("午饭后按雨势选走法", "d2-art", "看大学路这段"),
    ("上午先定参观地点", "d3-beer", "看开放和改线"),
    ("上车前核对火车站", "d4-train", "看去威海的车票"),
    ("登岛前确定回船", "d5-check", "看登船与会合步骤"),
    ("午饭前把行李放好", "d6-checkin", "看芝罘落脚"),
    ("午后留足回程余量", "d7-return", "看接车和集合"),
    ("按票面重算出门时间", "d8-airport", "看送机步骤"),
)
STAY_NOTES = (
    "老城步行两天，第 4 天按票面去车站。",
    "高铁到威海站后先放箱，登岛当天早走。",
    "芝罘连住，包车往返蓬莱，末日从烟台飞。",
)
MEAL_GUIDES = (
    (
        ("老城午饭", "中山路", "五六人可点一只香酥鸡配青菜与主食。想吃得简单，就各点鲅鱼水饺。", ("chicken", "dumpling")),
        ("两顿不同的海鲜", "老城或浮山湾", "第 2 天晚饭用辣炒蛤蜊开桌，第 3 天看海后换一份炸蛎黄分着尝。", ("spicy-clams", "fried-oysters")),
    ),
    (
        ("抵达威海的晚饭", "韩乐坊", "先找能坐齐五六人的店，石锅饭做主食，甜辣炸鸡点一份分享。", ("bibimbap", "yangnyeom")),
        ("从岛上回来", "长峰邻里", "想吃整桌就问鱼锅饼子的份量，想试几样时令海味则先问加工费。", ("fish-pot", "seafood")),
    ),
    (
        ("芝罘老城晚饭", "所城里附近", "海肠捞饭和焖子都可以先点一小份，同行分尝后再加主食。", ("sea-rice", "menzi")),
        ("出蓬莱阁以后", "蓬莱城区", "下午还要游览就先吃小面，有一段完整午休再考虑蒸汽海鲜。", ("noodle", "pl-steam")),
    ),
)
SCENES = (
    ("church", "青岛", "d2-church", "church"),
    ("stone-villa", "青岛", "d3-badaguan", "badaguan"),
    ("yuehai", "威海", "d4-lighthouse", "lighthouse-wh"),
    ("suocheng", "烟台", "d6-suo", "suocheng"),
)
PLACE_REGIONS = tuple(city[0] for city in CITIES) + ("出发与返程",)
BOOKING_STEPS = (
    ("先定机酒", "从第 8 天回自贡倒排", ("flight", "rooms", "meeting")),
    ("再订车票和景区", "同一车次、同一参观时段", ("rail", "scenic", "vehicles")),
    ("出发前复核", "风雨、行李与离线凭证", ("weather-check", "bag", "offline")),
    ("返程前一晚", "按票面重算出门时间", ("backcheck",)),
)
BUDGET_GROUPS = (
    ("交通", "transport", {"air", "sc-rail", "qd-wh", "wh-yt", "pl-car", "yt-taxi", "city"}),
    ("住宿", "stay", {"qd-rooms", "wh-rooms", "yt-rooms"}),
    ("餐饮", "food", {"meals"}),
    ("门票与船票", "tickets", {"tickets"}),
    ("预备金", "buffer", {"buffer"}),
    ("威海加住日", "extra", {"extra-weihai"}),
)
MAP_WINDOW = (118.46, 35.73, 123.72, 38.25)
COVER_PORTRAIT_MEDIA = "screen and (max-width: 700px) and (orientation: portrait)"
MAP_STOPS = (
    ("qingdao", "青岛", 1, "第 1–3 天", 120.32, 36.075, "above"),
    ("weihai", "威海", 4, "第 4–5 天", 122.11, 37.489, "right"),
    ("yantai", "烟台", 6, "第 6、8 天", 121.39, 37.536, "below"),
    ("penglai", "蓬莱", 7, "第 7 天", 120.75, 37.814, "left"),
)
DAY_REFERENCE = re.compile(r"D([6-8])(?!\d)|(第\s*)([6-8])(\s*天)")
EXTRA_KEY = "extra"
EXTRA_COST = {"id": "extra-weihai", "label": "威海加住一晚、当天餐费与市内交通",
              "group": "extra", "basis": "group", "amount": 1410, "amount_max": 2600}
DAY_MEETINGS = (
    ("d1-airport", "tfu", "到机场集合"),
    ("d2-bridge", "zhanqiao", "栈桥岸上入口"),
    ("d3-beer", "beer", "开馆时博物馆门口"),
    ("d4-checkout", "qd-hotel", "青岛酒店出发"),
    ("d5-board", "liugong-port", "大陆码头大厅"),
    ("d6-transfer", "wh-hotel", "威海酒店出发"),
    ("d7-car", "yt-hotel", "芝罘酒店出发"),
    ("d8-airport", "yt-hotel", "芝罘酒店送机"),
)
EXTRA_STOPS = (("half-moon", "08:30"), ("haiyuan", "10:30"), ("wh-mall", "12:15"), ("sea-park", "14:30"),
               ("hanle", "17:30"), ("wh-hotel", None))
LITE_PLACES = {"zhanqiao", "zhongshan", "church", "may4", "xingfu", "photo-frame", "liugong-port",
               "liugong-pier", "half-moon", "yt-hill", "penglai", "ynt"}
DISHES = (
    ("青岛", "辣炒蛤蜊", "spicy-clams", "d2-dinner", "pichai", "中山路晚餐先点一盘辣炒蛤蜊分着尝。想吃得清淡，可请店家少放辣椒。"),
    ("威海 · 韩乐坊", "韩式甜辣炸鸡", "yangnyeom", "d4-dinner", "hanle", "在韩乐坊逛夜市，可点一份甜辣炸鸡分着吃，怕辣就选原味。"),
    ("烟台 · 芝罘", "福山大面", "fushan-noodles", "d6-checkin", "nanhong", "第 6 天午饭想吃面，可在芝罘老城找福山大面，问清当天能选的粗细和卤子。"),
    ("青岛", "鲅鱼水饺", "dumpling", "d2-lunch", "qd-fish-dumplings", "逛完中山路，想吃鲅鱼水饺就去海泊路裕兴里的船歌。可以再点一盘蛤蜊。"),
    ("威海 · 韩乐坊", "石锅拌饭", "bibimbap", "d4-dinner", "hanle", "到威海第一晚，在韩乐坊挑一家韩餐店点热石锅拌饭。怕辣可以请店家分装辣酱。"),
    ("烟台 · 芝罘", "海肠捞饭", "sea-rice", "d6-dinner", "benjia", "逛完所城里，点一份韭菜海肠浇饭。五六个人可以先点一份分着尝，再搭一盘焖子。"),
    ("威海", "清蒸海鲜", "seafood", "d5-dinner", "changfeng", "下岛后去长峰邻里，先问斤重和加工费，再选当日有的虾、蛤蜊或熟牡蛎。"),
    ("烟台 · 蓬莱", "蓬莱小面", "noodle", "d7-lunch", "noodles", "游完水城后吃一碗细面和鱼卤。建兴面馆售完时，可就近找同类小面。"),
    ("青岛", "春和楼香酥鸡", "chicken", "d2-lunch", "chunhe", "逛完教堂广场，午饭到中山路春和楼。五六个人可点一只香酥鸡，再配蒸饺和青菜。"),
    ("烟台 · 芝罘", "烟台焖子", "menzi", "d6-dinner", "benjia", "逛完所城里，可以点煎焖子配海肠捞饭。想尝小吃摊的做法，也可到老城小吃街找。"),
    ("青岛", "排骨米饭", "pork-ribs", "d2-lunch", "zhongshan", "在中山路走累了，可以各点一份炖排骨配米饭。五六人同行再加一份时蔬。"),
    ("威海 · 韩乐坊", "韩式炒年糕", "tteokbokki", "d4-dinner", "hanle", "逛韩乐坊时先点一小份酱汁炒年糕。几个人分尝，还能留点食量吃正餐。"),
    ("烟台 · 芝罘", "烟台苹果", "yantai-apples", "d6-checkin", "nanhong", "逛芝罘老城遇到水果铺，可问有没有栖霞产的苹果。挑几只带回酒店分吃。"),
    ("青岛 · 中山路", "海菜凉粉", "sea-jelly", "d2-lunch", "zhongshan", "海藻熬汁凝成的凉粉清凉滑口，常配蒜、醋或调味酱。老城午餐可以先点一小碗分尝，问店家能否把蒜汁与辣油单放。"),
    ("青岛 · 台东", "青岛锅贴", "potstickers", "d3-lunch", "taidong", "到台东找现煎锅贴，焦脆的一面是特色。五六人可以挑两种馅各来一份，再配热汤；当午饭吃按每人食量补单。"),
    ("青岛 · 浮山湾", "炸蛎黄", "fried-oysters", "d3-dinner", "may4", "将牡蛎肉挂糊炸成小块，是青岛地方菜单里常见的吃法。晚餐到浮山湾附近鲁菜馆先问当天供应，点一小盘趁热分吃。"),
    ("威海 · 长峰", "鱼锅饼子", "fish-pot", "d5-dinner", "changfeng", "鲜鱼在锅里炖，玉米面饼子贴在锅沿，靠近汤汁的一边入味。想吃这道可先问市场周边鲁菜馆是否做整锅；确认鱼种、份量和刺多不多，五六人合点一锅。"),
    ("威海 · 长峰", "蒜蓉乳山牡蛎", "garlic-oyster", "d5-dinner", "changfeng", "想试本地牡蛎，先问产地、按个或按斤计价，再选蒜蓉烤或蒸熟的做法。五六人先按每人一只点，连着加工费一起确认。"),
    ("威海 · 韩乐坊", "韩式鱼饼串", "fishcake-skewer", "d4-dinner", "hanle", "薄鱼饼折成串，在汤锅里煮热。逛夜市先买两三串分尝，口味偏淡时可另外选蘸料，搭炒年糕还能换一口热汤。"),
    ("烟台 · 所城里", "胶东花饽饽", "flower-buns", "d6-dinner", "suocheng", "花饽饽是胶东有造型的蒸面点，庆贺用的造型通常较大。逛所城里的非遗小店时问是否有小份和当天现蒸款，想做伴手礼就问保存方式。"),
    ("烟台 · 芝罘", "胶东海菜包", "seaweed-bun", "d6-checkin", "nanhong", "胶东沿海把海菜做进包子馅，有的铺子会再加贝丁。烟台午饭可在老城面食店问当日馅料，先买一两个分尝，再搭热粥或小面。"),
    ("烟台 · 芝罘", "莱阳茌梨", "laiyang-pear", "d7-dinner", "chaoyang", "这类烟台地方果品适合当餐后水果。随晚餐在芝罘找水果店时先问产地、时令及能否按个买，同行分尝即可，无需另去莱阳。"),
    ("青岛 · 中山路", "郑庄脂渣", "crispy-pork", "d2-dinner", "zhongshan", "青岛口味的猪肉脂渣，咸香偏脆。逛老城时可在特产店问郑庄脂渣，先买小袋分尝。带走前看明保质期和保存条件。"),
    ("威海 · 长峰", "葱烧海参", "braised-cucumber", "d5-dinner", "changfeng", "威海鲁菜里常见的海参做法，葱段煸香后入汁。想加菜可在长峰附近鲁菜馆问是否供应、按位还是按盘，以及能否做成共享小份。"),
    ("烟台 · 蓬莱", "蓬莱八仙宴", "eight-immortals", "d7-lunch", "", "蓬莱以八仙故事命名的主题宴席。可提前问海情广场或宝龙海上仙街一带的鲁菜馆，五六人能否做小份或单点几道，确认总价和备餐时间。插图以齐鲁八仙宴展陈实拍为参考。赶下午行程时，午饭照常吃小面。"),
    ("烟台 · 蓬莱", "蓬莱蒸汽海鲜", "pl-steam", "d7-lunch", "", "想把蓬莱午饭吃长一点，可去海情广场或抹直口一带找蒸汽海鲜。五六人先问时令贝虾的重量、锅价和加工费，合点一锅，再配小面或一盘青菜。插图参考青岛店家的同类蒸锅实拍。"),
)
MEAL_AREAS = {"hanle", "pichai", "nanhong", "zhongshan", "may4", "taidong", "changfeng", "suocheng", "chaoyang"}
FOOD_LEADS = {"spicy-clams", "potstickers", "fish-pot", "yangnyeom", "sea-rice", "noodle"}
SIGHT_LEADS = {2: "church", 3: "badaguan", 4: "lighthouse-wh", 5: "liugong",
               None: "half-moon", 6: "chaoyang", 7: "penglai"}
MENU_AREAS = ("中山路 · 台东 · 浮山湾", "韩乐坊 · 长峰", "芝罘老城 · 蓬莱")
FOOD_EVIDENCE = {
    "sea-jelly": ("青岛市文旅局 · 街巷特色美食", "https://www.qingdao.gov.cn/zwgk/xxgk/whly/gkml/gzxx/202512/t20251222_10415836.shtml"),
    "potstickers": ("青岛市文旅局 · 街巷特色美食", "https://www.qingdao.gov.cn/zwgk/xxgk/whly/gkml/gzxx/202512/t20251222_10415836.shtml"),
    "fried-oysters": ("青岛早报 · 青岛食材节评选", "https://epaper.qingdaonews.com/qdzb/resfile/2024-12-13/A03/qdzb-20241213-A03.pdf"),
    "fish-pot": ("威海日报 · 鱼锅饼子", "https://www.whnews.cn/news/node/2021-10/02/content_7194199.htm"),
    "garlic-oyster": ("威海市政府 · 威海味与乳山牡蛎", "https://www.weihai.gov.cn/art/2025/7/23/art_58817_5668927.html"),
    "fishcake-skewer": ("威海市政府 · 韩乐坊与夜市小吃", "https://www.weihai.gov.cn/art/2025/7/23/art_58817_5668927.html"),
    "flower-buns": ("烟台文旅局 · 非遗美食生活周", "https://whlyj.yantai.gov.cn/art/2025/9/12/art_42161_2928101.html"),
    "seaweed-bun": ("烟台文旅局 · 非遗美食生活周", "https://whlyj.yantai.gov.cn/art/2025/9/12/art_42161_2928101.html"),
    "laiyang-pear": ("烟台文旅局 · 烟台水果与莱阳梨", "https://whlyj.yantai.gov.cn/col/col42216/art/2026/art_1e401e77e8b44945a0152c8bd85befb9.html"),
    "crispy-pork": ("青岛早报 · 青岛老字号与脂渣", "https://epaper.qingdaonews.com/qdzb/h5/html5/2026-01/22/content_144796_3066822.htm"),
    "braised-cucumber": ("威海公共文旅服务云 · 威海味道", "https://www.whggwly.com/new-25480.html"),
    "eight-immortals": ("烟台市政府 · 蓬莱风味与就餐片区", "https://www.yantai.gov.cn/art/2023/11/9/art_50727_3154373.html"),
    "pl-steam": ("烟台市政府 · 蓬莱蒸汽海鲜与就餐片区", "https://www.yantai.gov.cn/art/2023/11/9/art_50727_3154373.html"),
}
CHURCH_REFERENCE = "https://www.qingdao.gov.cn/yfqd/qdwl/cjfw/wyqtsjd/202009/t20200910_521996.shtml"
KINDS = {"sight": "景点", "stay": "住宿", "food": "美食", "transport": "交通", "other": "其他"}
AMAP_HOST = "uri.amap.com"
AMAP_SOURCE = "jiaodong-roadbook"


def join(values):
    return "".join(values)


def data_url(path):
    media_type = {".webp": "image/webp", ".woff2": "font/woff2"}[path.suffix]
    return f"data:{media_type};base64," + b64encode(path.read_bytes()).decode("ascii")


def place_url(place_id):
    return "#place-" + place_id


def activity_label(item):
    return item["title"].removeprefix("示例航段 · ")


def link(href, label, classes="text-action", flags=""):
    return f'<a class="{classes}" href="{quoted(href)}"{flags}>{quoted(label)}</a>'


def citation(href, label, classes="source-link"):
    return link(href, label, classes, ' target="_blank" rel="noopener noreferrer"')


def amap_url(path, /, **params):
    query = urlencode({**params, "src": AMAP_SOURCE, "callnative": "1"})
    return f"https://{AMAP_HOST}/{path}?{query}"


def amap_destination(href):
    url = urlsplit(href)
    if url.scheme != "https" or url.username or url.password:
        return None
    path = url.path.strip("/")
    if url.hostname == AMAP_HOST and path in ("search", "marker", "poidetail", "navigation"):
        params = dict(parse_qsl(url.query))
        return amap_url(path, **params)
    if url.hostname in ("www.amap.com", "ditu.amap.com"):
        poi = re.fullmatch(r"place/([A-Z0-9]+)", path)
        if poi:
            return amap_url("marker", poiid=poi[1])
    return None


def amap_link(href, key, name, address="", label="高德地图", classes="text-action", city=""):
    flags = (
        f' data-amap="{quoted(key)}"'
        f' data-amap-name="{quoted(name)}" data-amap-address="{quoted(address)}"'
        f' data-amap-city="{quoted(city)}"'
    )
    return link(href, label, classes, flags)


def variant(eight, nine):
    if eight == nine:
        return quoted(eight)
    return f'<span data-plan-eight="{quoted(eight)}" data-plan-nine="{quoted(nine)}">{quoted(eight)}</span>'


def shifted_days(value):
    def shift(match):
        if match[1]:
            return f"D{int(match[1]) + 1}"
        return f"{match[2]}{int(match[3]) + 1}{match[4]}"
    return (DAY_REFERENCE.sub(shift, value)
            .replace("威海 D4–D5 韩乐坊", "威海 D4–D6 韩乐坊")
            .replace("威海两晚", "威海三晚"))


def plan_text(value):
    return variant(value, shifted_days(value))


def plan_paragraph(value, style="", nine=None):
    if not value:
        return ""
    attrs = f' class="{style}"' if style else ""
    return f"<p{attrs}>{plan_text(value) if nine is None else variant(value, nine)}</p>"


def day_label(number, fmt="第 {} 天"):
    if number == EXTRA_KEY:
        return quoted(fmt.format(6))
    return variant(fmt.format(number), fmt.format(number + (number >= 6)))


class FieldGuide:
    def __init__(self, spec, art, coastline, folder, asset_url=data_url, downloads=(), lite=False):
        self.spec = spec
        self.trip = spec["trip"]
        self.route = spec["routes"][0]
        self.key = self.route["id"]
        self.days = self.route["days"]
        self.places = {}
        for place in spec["places"]:
            place = dict(place)
            map_links, references = [], []
            for entry in place.get("links", []):
                if (target := amap_destination(entry["url"])):
                    map_links.append(target)
                else:
                    references.append(entry)
            if not map_links:
                city = place["area"].split(" · ", 1)[0]
                keyword = "刘公岛旅游码头" if place["id"] == "liugong-pier" else place["name"]
                map_links = [amap_url("search", keyword=keyword, city=city)]
            place["links"] = [{"label": "高德地图", "url": url} for url in map_links] + references
            self.places[place["id"]] = place
        self.sources = {source["id"]: source for source in spec["sources"]}
        self.activities = {item["id"]: (day, item) for day in self.days for item in day["items"]}
        self.day_numbers = {item["id"]: idx for idx, day in enumerate(self.days, 1) for item in day["items"]}
        self.folder = folder
        self.art = art
        self.asset_url = asset_url
        self.downloads = downloads
        self.lite = lite
        self.embedded_art = set()
        self.coastline = coastline
        self.place_stories = json.loads((folder / "place-stories.json").read_text(encoding="utf-8"))
        self.place_media = json.loads((folder / "place-media.json").read_text(encoding="utf-8"))
        self.filmstrip = json.loads((folder / "place-filmstrip.json").read_text(encoding="utf-8"))
        self.sights = json.loads((folder / "sight-catalog.json").read_text(encoding="utf-8"))
        meals = json.loads((folder / "meals.json").read_text(encoding="utf-8"))
        self.meals = meals["stops"]
        self.venues = meals["venues"]
        self.meals_checked_on = meals["checked_on"]
        self.dish_names = {art: title for _, title, art, *_ in DISHES}
        self.calendar = list(enumerate(self.days, 1))
        self.calendar.insert(5, (EXTRA_KEY, {"label": self.sights["extra_day"]["title"]}))
        if set(self.place_stories) != set(self.places) or set(self.place_media) != set(self.places):
            raise ValueError("地点简介和图集必须对应行程地点")
        catalog = [row[0] for city in self.sights["cities"] for group in city["groups"] for row in group["sights"]]
        if set(catalog) != {key for key, place in self.places.items() if place["category"] == "sight"}:
            raise ValueError("所有景点都应出现在三城图册中")
        if len(catalog) != len(set(catalog)):
            raise ValueError("景点在图册中出现了两次")
        self.sight_count = len(catalog)
        for record in art.values():
            self.art_path(record["file"])
            if record.get("thumb"):
                self.art_path(record["thumb"])
        for place_id, photos in self.place_media.items():
            if len(photos) < 2:
                raise ValueError(f"{place_id} 需要至少两张可追溯的参考图")

    def day_id(self, number):
        return "extra-day" if number == EXTRA_KEY else f"route-{self.key}--day-{number}"

    @staticmethod
    def photo_id(number):
        return f"photo-day-{number}"

    def event_id(self, item_id):
        return f"event-{self.key}--{item_id}"

    def day_link(self, number, label, classes="text-action"):
        return link("#" + self.day_id(number), label, classes)

    def day_reference(self, number, fmt="看第 {} 天"):
        return f'<a class="text-action" href="#{self.day_id(number)}">{day_label(number, fmt)}</a>'

    def evidence(self, item):
        return join(
            citation(self.sources[key]["url"], self.sources[key]["title"])
            for key in item.get("source_ids", [])
        )

    def art_path(self, name):
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or "places" in path.parts or path.suffix != ".webp":
            raise ValueError(f"插画资产不能指向原片 {name}")
        return self.folder / "art" / path

    def image(self, key, cover=False, caption_name=True):
        record = self.art[key]
        self.embedded_art.add(key)
        path = self.art_path(record["file"])
        address = self.asset_url(self.thumbnail(path) if self.lite else path)
        attrs = 'fetchpriority="high"' if cover else 'loading="lazy" decoding="async"'
        dimensions = ' width="1280" height="854"' if cover else ""
        art = f'<img src="{address}" alt="{quoted(record["alt"])}"{dimensions} {attrs}>'
        if cover:
            vertical = self.art_path("qingdao-phone.webp")
            portrait = self.thumbnail(vertical) if self.lite else vertical
            width, height = (432, 912) if self.lite else (863, 1822)
            art = (f'<picture><source media="{COVER_PORTRAIT_MEDIA}" '
                   f'srcset="{self.asset_url(portrait)}" width="{width}" height="{height}">{art}</picture>')
        credit = link(record["reference"], record.get("reference_label", "实拍参考"),
                      "image-source", ' target="_blank" rel="noopener noreferrer"')
        art_class = "cover-plate" if cover else "art-plate"
        caption = f'{quoted(record["name"])} · 据实拍生成' if caption_name else "据实拍生成"
        label = '<span class="cover-photo-label phone-only">看横幅</span>' if cover else ""
        action = "看横幅全图" if cover else "看全幅"
        opener = (f'<button class="image-opener" type="button" aria-haspopup="dialog" '
                  f'aria-label="{action} · {quoted(record["name"])}" hidden><span aria-hidden="true"></span>{label}</button>')
        return (
            f'<figure class="{art_class}" data-art="{key}" data-art-title="{quoted(record["name"])}">'
            f'<div class="art-image">{art}{"" if cover else opener}</div>'
            f'<figcaption><span>{caption}</span>{credit}{opener if cover else ""}</figcaption></figure>'
        )

    def place_link(self, place_id):
        return link(place_url(place_id), self.places[place_id]["name"], "inline-place")

    def edited_photo_path(self, record):
        original = PurePosixPath(record["file"])
        if original.parts != ("places", original.name) or original.suffix != ".webp":
            raise ValueError(f"未知的实拍参考路径 {original}")
        picture = self.folder / "art" / "stylized-places" / original.name
        if not picture.is_file():
            raise ValueError(f"还没有根据实拍绘制 {original.name}")
        if picture.read_bytes() == (self.folder / "art" / original).read_bytes():
            raise ValueError(f"展示图与原片相同 {original.name}")
        return picture

    def actions(self, item):
        content = external_links(item.get("links", [])) + self.evidence(item)
        return f'<div class="actions">{content}</div>' if content else ""

    def connections(self, item):
        ids = dict.fromkeys(item[key] for key in ("from_id", "to_id", "place_id") if item.get(key))
        if not ids:
            return ""
        separator = '<span class="connection-divider" aria-hidden="true">→</span>'
        return f'<p class="connections">{separator.join(self.place_link(key) for key in ids)}</p>'

    def field_steps(self, item, label="操作步骤"):
        rows = []
        for step in item.get("steps", []):
            places = step.get("places", [])
            links = (
                f'<div class="field-step-links">{"".join(self.place_link(key) for key in places)}</div>'
                if places else ""
            )
            rows.append(
                f'<li><strong class="field-step-name">{plan_text(step["label"])}</strong>'
                f'<div>{plan_paragraph(step["detail"])}{links}</div></li>'
            )
        return f'<ol class="field-steps" role="list" aria-label="{label}">{"".join(rows)}</ol>' if rows else ""

    def stops(self):
        return join(
            f'<a href="#{self.day_id(first)}"><strong>{name}</strong>'
            f'<span class="trip-meta"><span>{self.city_dates(first, last)}</span> '
            f'<span>{variant(f"{area} · {nights} 晚", f"{area} · {nights + (first == 4)} 晚")}</span></span>'
            f'<span class="trip-stop-note">{quoted(note)}</span></a>'
            for (name, area, nights, first, last, _, _), note in zip(CITIES, STAY_NOTES)
        )

    def day_tabs(self):
        return join(
            f'<a href="#{self.day_id(number)}" data-day-select="{number}" data-day-name="{quoted(day["label"])}"'
            f' aria-label="第 {6 if number == EXTRA_KEY else number} 天 {quoted(day["label"])}"'
            f'{" hidden" if number == EXTRA_KEY else ""}>'
            f'<b>{day_label(number, "{:02d}")}</b><span class="day-dot" aria-hidden="true"></span>'
            f'<span class="day-label">{quoted(DAY_INDEX_LABELS.get(day["label"], day["label"]))}</span></a>'
            for number, day in self.calendar
        )

    @staticmethod
    def city_dates(first, last):
        return variant(f"第 {first}–{last} 天", f"第 {first + (first >= 6)}–{last + (last >= 5)} 天")

    def chapters(self):
        return join(
            f'<aside class="city-chapter" id="{anchor}" data-city-chapter="{first}" data-last="{last}">'
            f'<details class="sheet"><summary>{name} · {variant(f"{area} {nights} 晚", f"{area} {nights + (first == 4)} 晚")}</summary>'
            f'<div class="sheet-body"><h3>{quoted(scene["title"])}</h3>{paragraph(scene["summary"])}'
            f'{link(place_url(hotel), "查住宿地址", "chapter-hotel")}</div></details></aside>'
            for (name, area, nights, first, last, anchor, hotel), scene in zip(CITIES, self.trip["scenes"])
        )

    def map_pins(self):
        west, south, east, north = MAP_WINDOW
        locations = []
        for key, name, day, dates, lon, lat, side in MAP_STOPS:
            x = (lon - west) / (east - west) * 100
            y = (north - lat) / (north - south) * 100
            locations.append(
                f'<a class="coast-pin pin-{side}" href="#{self.photo_id(day)}" data-stop="{key}" '
                f'data-x="{x:.4f}" data-y="{y:.4f}" style="--pin-x:{x:.4f}%;--pin-y:{y:.4f}%" '
                f'data-pin-day="{day}" aria-label="{name} · {dates}"><span>{name}</span></a>'
            )
        return join(locations)

    def atlas_pages(self):
        arts = dict(enumerate(DAY_ART, 1))
        arts[EXTRA_KEY] = ("half-moon-coast", "weihai", "half-moon")
        return join(
            f'<article class="atlas-page" id="{self.photo_id(number)}" data-atlas-day="{number}" data-map-stop="{region}" '
            f'data-atlas-title="{quoted(self.art[key]["name"])}" aria-label="{quoted(day["label"])}"'
            f'{" hidden" if number == EXTRA_KEY else ""}>'
            f'{self.image(key, caption_name=False)}'
            f'<div class="atlas-caption"><div><p class="day-meta">{day_label(number)} · {quoted(DAY_INDEX_LABELS.get(day["label"], day["label"]))}</p>'
            f'<h4>{quoted(self.art[key]["name"])}</h4></div>'
            f'<div class="atlas-links">{self.day_link(number, "看当天安排")}'
            f'{link(place_url(place), "查图中地点")}</div></div></article>'
            for number, day in self.calendar for key, region, place in (arts[number],)
        )

    def scenes(self):
        cards = []
        for art, city, item, place in SCENES:
            number = self.day_numbers[item]
            name = quoted(self.art[art]["name"])
            cards.append(
                f'<article class="scene-card" id="scene-{art}" data-scene-day="{number}">'
                f'{self.image(art, caption_name=False)}<div class="scene-copy">'
                f'<p class="day-meta">{city} · {day_label(number)}</p><h3>{name}</h3><div class="scene-links">'
            f'{link(place_url(place), "地点详情")}'
            f'<a class="text-action" href="#{self.event_id(item)}">{day_label(number, "去第 {} 天行程")}</a></div></div></article>'
            )
        return join(cards)

    def clock_strip(self, number, day):
        marks = []
        for item in day["items"]:
            stamp = item_start(item)
            if not stamp:
                continue
            when = event_time(stamp, day)
            marks.append((when.hour * 60 + when.minute, when.strftime("%H:%M"), item))
        if len(marks) < 2 or marks[-1][0] <= marks[0][0]:
            return ""
        first, first_stamp, item = marks[0]
        last, last_stamp, _ = marks[-1]
        control = f"clock-day-{number}"
        ticks = join(
            f'<i class="time-mark" style="--mark:{(minute - first) / (last - first) * 100:.3f}%" '
            f'data-minute="{minute}" data-stamp="{stamp}" data-event="{self.event_id(activity["id"])}" '
            f'data-name="{quoted(activity_label(activity))}"></i>'
            for minute, stamp, activity in marks
        )
        title = activity_label(item)
        return (
            f'<div class="day-clock js-only" data-clock><label for="{control}">拖动浏览当天时刻</label>'
            f'<div class="clock-axis"><div class="clock-ticks" aria-hidden="true">{ticks}</div>'
            f'<input id="{control}" type="range" min="{first}" max="{last}" value="{first}" step="1" '
            f'aria-valuetext="{first_stamp} {quoted(title)}"></div>'
            f'<div class="clock-ends" aria-hidden="true"><span>{first_stamp}</span><span>{last_stamp}</span></div>'
            f'<div class="clock-preview"><p aria-live="polite"><time datetime="{first_stamp}" data-clock-time>{first_stamp}</time>'
            f'<span data-clock-name>{quoted(title)}</span></p>'
            f'{link("#" + self.event_id(item["id"]), "展开", flags=" data-clock-link")}</div></div>'
        )

    def fallback(self, option, number, index):
        anchor = f"{self.day_id(number)}--fallback-{index}"
        place_id = option.get("place_id")
        destination = ""
        if place_id:
            place = self.places[place_id]
            destination = (
                f'<div class="fallback-destination">{self.place_link(place_id)}'
                f'{paragraph(place.get("address", ""), "address")}</div>'
            )
        resume = option.get("resume_item_id")
        continuation = ""
        if resume:
            _, item = self.activities[resume]
            continuation = link("#" + self.event_id(resume), f"接回 {item_start(item)} · {item['title']}")
        return (
            f'<details class="fallback" id="{anchor}"><summary>{quoted(option["title"])}</summary>'
            f'<div class="fallback-body"><p class="condition">{quoted(option["trigger"])}</p>{destination}'
            f'{self.field_steps(option, "改线步骤")}{plan_paragraph(option["detail"], "activity-context")}'
            f'{plan_paragraph(option.get("cost_note", ""), "muted")}{continuation}{self.actions(option)}</div></details>'
        )

    def activity(self, item):
        title = item["title"]
        clock = item_start(item)
        arrival = item.get("arrive_by")
        deadline = ""
        if arrival:
            deadline = f'<p class="activity-limit">{quoted(item.get("arrive_label", "最晚抵达"))} <strong>{clock_face(arrival)}</strong></p>'
        details = f'<p class="elapsed">{item_clocks(item, " – ")}</p>' if item.get("end") else ""
        status = '<small class="sample">示例</small>' if title.startswith("示例航段") or "参考窗口" in title else ""
        short_title = activity_label(item)
        share = ""
        if item["id"] == "d5-back":
            share = self.meeting_button(5, "liugong-pier", "14:30", "回船会合目标，按当天末船可提前")
        elif item["id"] == "d7-return":
            share = self.meeting_button(7, "pl-pickup", "16:00", "蓬莱返城上车")
        return (
            f'<details class="activity" id="{self.event_id(item["id"])}">'
            f'<summary>{clock_face(clock) if clock else "<span></span>"}<span>{quoted(short_title)}{status}</span></summary>'
            f'<div class="activity-body">{details}{self.connections(item)}{deadline}{self.meal_hint(item["id"])}{self.field_steps(item)}'
            f'{plan_paragraph(item.get("detail", ""), "activity-context")}'
            f'{share}{self.actions(item)}</div></details>'
        )

    def meeting_button(self, day, place_id, clock, note, actual_return=False):
        place = self.places[place_id]
        navigation = place["links"][0]["url"]
        details = json.dumps({"day": str(day), "clock": clock, "name": place["name"], "note": note,
                              "address": place["address"], "map": navigation, "return": actual_return},
                             ensure_ascii=False, separators=(",", ":"))
        return (
            f'<button type="button" class="text-action copy-meeting js-only" data-meeting="{quoted(details)}">'
            f'<span data-copy-label>复制集合点</span><span class="sr-only"> · {quoted(note)}</span></button>'
        )

    def day_meeting(self, number):
        item_id, place, note = DAY_MEETINGS[number - 1]
        day, item = self.activities[item_id]
        clock = event_time(item_start(item), day).strftime("%H:%M")
        return self.meeting_button(number, place, clock, note, number == len(self.days))

    def schedule(self, number, day):
        day_id = self.day_id(number)
        stage_tabs, stages = [], []
        choices = list(enumerate(day.get("alternatives", []), 1))
        for index, (title, items) in enumerate(group_day_items(day), 1):
            anchor = f"{day_id}--stage-{index}"
            heading = f'<h4>{quoted(title)}</h4>' if title else ""
            if title:
                stage_tabs.append(link("#" + anchor, title, "jump-link"))
            rows = []
            for item in items:
                rows.append(self.activity(item))
                rows.extend(
                    self.fallback(option, number, idx) for idx, option in choices
                    if option.get("decision_item_id") == item["id"]
                )
            stages.append(f'<div class="day-stage" id="{anchor}">{heading}{"".join(rows)}</div>')
        jumps = (f'<nav class="stage-jumps" data-stage-day="{number}" aria-label="第 {number} 天各段">'
                 f'{"".join(stage_tabs)}</nav>') if stage_tabs else ""
        alternatives = join(self.fallback(option, number, idx) for idx, option in choices if not option.get("decision_item_id"))
        forecast = ""
        ferry_times = ""
        if number == 5:
            ferry = (("d5-check", "查船班的时间"), ("d5-board", "到大陆码头"), ("d5-back", "岛上会合目标"))
            periods = join(
                f'<a href="#{self.event_id(key)}">{clock_face(item_start(self.activities[key][1]))}<span>{label}</span></a>'
                for key, label in ferry
            )
            fallback = next(idx for idx, option in choices if option.get("decision_item_id") == "d5-check")
            official = citation(self.sources["wh-boat"]["url"], "查官方船班", "text-action")
            forecast = (f'<nav class="ferry-links" aria-label="刘公岛船班与备选">{official}'
                        f'{link(f"#{day_id}--fallback-{fallback}", "停航怎么走")}</nav>')
            ferry_times = f'<nav class="ferry-times" aria-label="刘公岛登船时刻">{periods}</nav>'
        if number == len(self.days):
            forecast = link(f"#field-{self.key}--event-{self.route['return_item_id']}", "打开机场时限与返程试算", "button primary")
        stay = f'<p class="day-stay">住宿 {self.place_link(day["stay_id"])}</p>' if day.get("stay_id") else ""
        place_list = link(f"#place-lookup?on={number}", "查当天地址", "text-action day-places")
        meta = " · ".join(day[key] for key in ("area", "pace") if day.get(key))
        day_story = paragraph(day.get("story", ""), "day-story")
        decision, item_id, action = DAY_DECISIONS[number - 1]
        guidance = (
            f'<details class="day-guidance" open><summary><h4>{quoted(decision)}</h4></summary>'
            f'{plan_paragraph(day.get("focus", ""), "day-focus")}{link("#" + self.event_id(item_id), action)}</details>'
        )
        expand = (
            f'<button class="detail-toggle js-only" type="button" data-day-expand '
            f'aria-expanded="false" aria-controls="{day_id}--schedule">展开当天细节</button>'
        )
        return (
            f'<article class="day-page" id="{day_id}" data-day-page="{number}" '
            f'data-scenery="{DAY_ART[number - 1][0]}" data-day-label="{quoted(DAY_INDEX_LABELS.get(day["label"], day["label"]))}" aria-labelledby="{day_id}-title">'
            f'<div class="day-brief"><header class="day-heading"><p class="day-meta">{day_label(number)} <span class="day-pace">{quoted(meta)}</span></p>'
            f'<h3 id="{day_id}-title">{quoted(day["title"])}</h3></header></div>'
            f'<div class="day-route">{forecast}<div class="day-controls">{place_list}{self.day_meeting(number)}{expand}</div>'
            f'{jumps}<div class="day-schedule" id="{day_id}--schedule">{"".join(stages)}</div>'
            f'{alternatives}{self.clock_strip(number, day)}{self.day_options(number)}</div>'
            f'<div class="day-companion">{ferry_times}{guidance}{day_story}{self.day_illustration(number)}{stay}</div></article>'
        )

    def day_illustration(self, number):
        art_key, _, place_id = DAY_ART[number - 1]
        art = self.art[art_key]
        title = quoted(art["name"])
        src = self.asset_url(self.thumbnail(self.art_path(art.get("thumb", art["file"]))))
        return (
            f'<figure class="day-illustration"><a href="{place_url(place_id)}" class="day-illustration-link">'
            f'<img src="{src}" alt="{quoted(art["alt"])}" loading="lazy" decoding="async" fetchpriority="low">'
            f'<span>{title}<span aria-hidden="true">↗</span></span></a></figure>'
        )

    def day_options(self, number):
        options = self.sights["day_choices"].get(str(number), [])
        if not options:
            return ""
        items = join(
            f'<li>{self.place_link(place_id)}{paragraph(description)}</li>'
            for place_id, description in options
        )
        return f'<details class="day-options sheet"><summary>顺路加站或替换 <span>{len(options)} 处</span></summary><ul>{items}</ul></details>'

    def extra_day(self):
        extra = self.sights["extra_day"]
        group = next(group for city in self.sights["cities"] for group in city["groups"] if group.get("extra_day"))
        previews = join(
            f'<a href="{place_url(place_id)}">{self.sight_image(place_id, 0)}'
            f'<span>{quoted(self.places[place_id]["name"])}</span></a>'
            for place_id, *_ in group["sights"]
        )
        rows = join(
            f'<li><span class="longer-clock">{quoted(clock)}</span>'
            f'<div>{link(place_url(place_id), title, "inline-place")}{paragraph(detail)}</div></li>'
            for clock, title, place_id, detail in extra["stages"]
        )
        return (
            '<section class="longer-route" id="extra-day" data-day-page="extra" data-day-label="威海多留一天" '
            'data-scenery="weihai" aria-labelledby="extra-day-title">'
            '<div><p class="day-meta">第 6 天 · 9 天 8 晚</p>'
            f'<h3 id="extra-day-title">{quoted(extra["title"])}</h3>{paragraph(extra["intro"])}'
            f'<div class="longer-sights">{previews}</div></div>'
            f'<div><div class="day-controls">{link("#place-lookup?on=extra", "查当天地址", "text-action day-places")}'
            f'{self.meeting_button(EXTRA_KEY, "half-moon", "08:30", "半月湾沙滩入口")}</div>'
            f'<ol>{rows}</ol>{self.extra_meal_hints()}<p class="longer-planning">{quoted(extra["planning"])}</p>'
            f'<nav class="longer-next" aria-label="九天行程后段">{self.day_link(6, "第 7 天 · 芝罘老城")}'
            f'{self.day_link(7, "第 8 天 · 蓬莱")}{self.day_link(8, "第 9 天 · 返程")}</nav></div></section>'
        )

    def meal_venue(self, key, meal_city):
        venue = self.venues[key]
        place = self.places.get(venue.get("place"), {})
        name = venue.get("name") or place["name"]
        address = venue.get("address") or place["address"]
        navigation = amap_destination(venue.get("map") or "")
        map_name = name
        inside = venue.get("place") in ("tfu", "ynt", "liugong-pier")
        if not navigation and place:
            navigation = place["links"][0]["url"]
            map_name = place["name"]
        source = citation(venue["source"], "门店资料")
        source_url = urlsplit(venue["source"])
        source_query = dict(parse_qsl(source_url.query)).get("query") if (
            source_url.hostname == "ditu.amap.com" and source_url.path == "/search"
        ) else None
        if not navigation:
            navigation = amap_url("search", keyword=source_query or name, city=venue["city"])
            if source_query:
                source = ""
        map_label = "高德查所在位置" if inside else "高德查店"
        city = venue.get("city") or place.get("area", "").partition(" · ")[0] or meal_city
        actions = amap_link(navigation, f"venue-{key}", map_name, address, map_label, city=city) + source
        return f'<li><strong>{quoted(name)}</strong>{paragraph(address, "meal-address")}<div class="food-actions">{actions}</div></li>'

    def meal_hint(self, item_id):
        meal = self.meals.get(item_id)
        if not meal:
            return ""
        dishes = join(link("#dish-" + key, self.dish_names[key]) for key in meal["dishes"])
        dish_links = f'<div class="food-actions meal-dishes">{dishes}</div>' if dishes else ""
        return (
            f'<section class="meal-stop" id="meal-{item_id}" aria-labelledby="meal-{item_id}-title">'
            f'<header><h5 id="meal-{item_id}-title">{quoted(meal["title"])}</h5>'
            f'<p class="meal-budget"><span>餐费预留</span> {quoted(meal["budget"])}</p></header>'
            f'{paragraph(meal["approach"], "meal-approach")}'
            f'<ul class="meal-venues">{join(self.meal_venue(key, meal["city"]) for key in meal["venues"])}</ul>'
            f'{paragraph(meal["order"], "meal-order")}{dish_links}</section>'
        )

    def extra_meal_hints(self):
        return join(
            f'<details class="sheet"><summary>{label}</summary>{self.meal_hint("extra-" + meal)}</details>'
            for meal, label in (("lunch", "12:15 · 环翠午饭"), ("dinner", "17:30 · 韩乐坊晚饭"))
        )

    def meal_index(self, city):
        stops = []
        for item_id, meal in self.meals.items():
            if meal["city"] != city:
                continue
            day = self.day_numbers.get(item_id, EXTRA_KEY)
            date = day_label(day)
            nine_only = ' data-nine-only hidden' if day == EXTRA_KEY else ""
            stops.append(
                f'<li{nine_only}><a href="#meal-{item_id}"><span>{date} · {quoted(meal["period"])}</span>'
                f'<strong>{quoted(meal["title"])}</strong></a></li>'
            )
        return (
            f'<nav class="meal-index" aria-label="{city}行程餐段"><ul>{join(stops)}</ul></nav>'
            f'<p class="meal-check">门店资料核对于 {quoted(self.meals_checked_on)}。用时和餐费供排程，营业、桌位与菜价按出发时复核。</p>'
        )

    def food(self):
        menus = {city: [] for city, *_ in CITIES}
        dishes = {art: dish for _, dish, art, *_ in DISHES}
        for area, dish, art, item, place, desc in sorted(DISHES, key=lambda row: row[2] not in FOOD_LEADS):
            city, _, district = area.partition(" · ")
            day = self.day_numbers[item]
            hour = int(item_start(self.activities[item][1]).partition(":")[0])
            period, meal = ("lunch", "午饭") if hour < 15 else ("dinner", "晚饭")
            date = day_label(day, "第 {} 天") + quoted(meal + (f" · {district}" if district else ""))
            source = FOOD_EVIDENCE.get(art)
            credit = citation(source[1], source[0]) if source else ""
            if place:
                where = link(place_url(place), "查附近用餐" if place in MEAL_AREAS else "查用餐地点")
            else:
                nearby = "蒸汽海鲜" if art == "pl-steam" else "鲁菜馆"
                where = amap_link(amap_url("search", keyword=f"蓬莱{nearby}", city="烟台"),
                                  f"food-{art}", f"蓬莱城区{nearby}", label=f"查蓬莱城区{nearby}")
            card = (
                f'<article class="food-card" id="food-{art}" data-menu-page="{art}">'
                f'{self.image(art, caption_name=False) if not self.lite or art in FOOD_LEADS else ""}'
                f'<details class="dish-details" id="dish-{art}">'
                f'<summary><span class="dish-day">{date}</span><span class="dish-name">{quoted(dish)}</span></summary>'
                '<div class="food-copy">'
                f'{plan_paragraph(desc, "dish-description")}<div class="food-actions">'
                f'{where}'
                f'<a class="text-action" href="#meal-{item}">{day_label(day, "去第 {} 天餐段")}</a>'
                f'{credit}</div></div></details>'
                f'<button class="want-dish js-only" type="button" data-menu-save aria-pressed="false">'
                f'<span aria-hidden="true"></span><span>想吃</span><span class="sr-only"> · {quoted(dish)}</span></button></article>'
            )
            menus[city].append((art, dish, period, card))
        return join(
            f'<section class="food-city" data-food-city="{quoted(city)}" '
            f'id="menu-city-{number}" data-scenery="{DAY_ART[CITIES[number - 1][3] - 1][0]}" aria-labelledby="menu-city-{number}-title">'
            f'<header><div><h3 class="subhead" id="menu-city-{number}-title">{quoted(city)}</h3>'
            f'<p class="menu-areas">{MENU_AREAS[number - 1]}</p></div><span>{len(cards)} 道</span></header>'
            f'{self.menu_book(city, number, cards)}'
            f'{self.meal_guides(MEAL_GUIDES[number - 1], dishes, self.meal_index(city))}'
            '</section>'
            for number, (city, cards) in enumerate(menus.items(), 1)
        )

    @staticmethod
    def turn_controls(track, label, total):
        return (
            '<div class="folio-turn js-only" role="group" aria-label="浏览顺序">'
            f'<button class="round-action" type="button" data-folio-step="-1" aria-controls="{track}" aria-label="上一{label}" disabled></button>'
            f'<output data-folio-position aria-live="polite">1 / {total}</output>'
            f'<button class="round-action" type="button" data-folio-step="1" aria-controls="{track}" aria-label="下一{label}"></button></div>'
        )

    def menu_book(self, city, number, cards):
        track = f"menu-pages-{number}"
        periods = {period for _, _, period, _ in cards}
        filters = join(
            f'<button type="button" data-menu-filter="{key}" aria-controls="{track}" aria-pressed="{str(key == "all").lower()}">{label}</button>'
            for key, label in (("all", "全部"), ("lunch", "午饭"), ("dinner", "晚饭"),
                               ("wanted", '想吃 <span data-menu-count>0</span>'))
            if key in periods or key in ("all", "wanted")
        )
        choices = join(
            f'<li><button type="button" data-menu-choice="{key}" data-meal-period="{period}" '
            f'aria-controls="food-{key}" aria-pressed="false">{quoted(dish)}</button></li>'
            for key, dish, period, _ in cards
        )
        return (
            f'<div class="menu-book" data-menu-book>'
            f'<div class="menu-toolbar js-only"><div class="menu-filters" role="group" aria-label="{city}菜品筛选">{filters}</div>'
            f'{self.turn_controls(track, "道菜", len(cards))}</div>'
            f'<ol class="menu-choices js-only" aria-label="{city}菜名">{choices}</ol>'
            f'<div class="food-city-grid" id="{track}" data-film aria-label="{city}菜图">{join(card for _, _, _, card in cards)}</div>'
            '<p class="menu-empty" data-menu-empty hidden>还没有选菜'
            '<button type="button" class="text-action" data-menu-show-all>浏览全部菜品</button></p></div>'
        )

    @staticmethod
    def meal_guides(guides, dishes, segments):
        return '<details class="meal-plan"><summary>按天找餐 · 五六人配餐</summary>' + segments + '<div class="meal-guides">' + join(
            f'<section><p class="meal-area">{quoted(area)}</p><h4>{quoted(title)}</h4>{paragraph(detail)}'
            f'<div class="meal-links">{join(link("#dish-" + key, dishes[key]) for key in dish_keys)}</div></section>'
            for title, area, detail, dish_keys in guides
        ) + '</div></details>'

    def food_tip(self):
        topic = next(tip for tip in self.spec["tips"] if tip["category"] == "美食")
        return f'<details class="sheet food-tip"><summary>五六人怎么点菜</summary><div class="sheet-body">{paragraph(topic["text"])}{self.actions(topic)}</div></details>'

    def place_atlas(self):
        landings, sections = [], []
        for city, (_, area, nights, start, end, _, hotel) in zip(self.sights["cities"], CITIES):
            name, anchor, lead = city["city"], city["id"], city["lead"]
            count = sum(len(group["sights"]) for group in city["groups"])
            landings.append(f'<a href="#{anchor}">{name}<small>{count} 处</small></a>')
            image_link = f'<a class="city-view" href="{place_url(lead)}" aria-label="看{quoted(self.places[lead]["name"])}详情">'
            groups = join(self.sight_group(group) for group in city["groups"])
            areas = join(
                link("#" + self.sight_group_id(group), group["title"], "city-area-link")
                for group in city["groups"]
            )
            sections.append(
                f'<article class="city-gallery" id="{anchor}" data-scenery="{DAY_ART[start - 1][0]}" aria-labelledby="{anchor}-title">'
                f'<header class="city-gallery-intro">{image_link}{self.sight_image(lead, -1, lead=True)}</a>'
                f'<div><p class="day-meta">{self.city_dates(start, end)} · {count} 处可游览</p>'
                f'<h3 id="{anchor}-title">{name}</h3><p class="city-gallery-heading">{quoted(city["heading"])}</p>'
                f'{paragraph(city["summary"])}<div class="city-gallery-links">{self.day_link(start, "看这一段的行程")}'
                f'<a class="text-action" href="{place_url(hotel)}">'
                f'{variant(f"住{area} {nights} 晚", f"住{area} {nights + (start == 4)} 晚")}</a></div>'
                f'<nav class="city-areas" aria-label="{name}可游览片区">{areas}</nav></div>'
                f'</header>{groups}</article>'
            )
        return f'<nav class="section-landings" data-section-index aria-label="跳至城市地点">{join(landings)}</nav>{join(sections)}'

    def thumbnail(self, path):
        thumb = self.folder / "art" / "thumbnails" / path.name
        return thumb if thumb.is_file() else path

    def sight_image(self, place_id, index, lead=False):
        photo = self.place_media[place_id][index]
        if "art" in photo:
            art = self.art[photo["art"]]
            path = self.art_path(art["file"] if lead else art.get("thumb", art["file"]))
        else:
            path = self.edited_photo_path(photo)
        if not lead or self.lite:
            path = self.thumbnail(path)
        return f'<img src="{self.asset_url(path)}" alt="{quoted(photo["caption"])}" loading="lazy" decoding="async">'

    @staticmethod
    def sight_group_id(group):
        return f'sights-day-{group["day"]}' if group.get("day") else "sights-extra-day"

    def sight_group(self, group):
        day = group.get("day")
        group_id = self.sight_group_id(group)
        track = f"{group_id}-frames"
        lead = SIGHT_LEADS[day]
        sights = sorted(group["sights"], key=lambda row: row[0] != lead)
        items = []
        for place_id, role, time, detail in sights:
            place = self.places[place_id]
            count = len(self.place_media[place_id])
            featured = place_id == lead
            picture = (
                f'<span class="sight-picture">{self.sight_image(place_id, 0, lead=featured and bool(self.downloads))}'
                f'<span>{count} 幅</span></span>' if not self.lite else ""
            )
            items.append(
                f'<li id="view-{place_id}" data-sight="{place_id}"{" data-sight-lead" if featured else ""}>'
                f'<a class="sight-card" href="{place_url(place_id)}">'
                f'{picture}'
                f'<span class="sight-card-title"><strong>{quoted(place["name"])}</strong><i aria-hidden="true">↗</i></span>'
                f'<span class="sight-use">{quoted(role)} · {quoted(time)}</span>'
                f'<span class="sight-line">{quoted(detail)}</span></a></li>'
            )
        directory, controls = "", ""
        if not self.lite:
            index = join(
                f'<li><a href="{place_url(key)}"><strong>{quoted(self.places[key]["name"])}</strong>'
                f'<small>{quoted(role)} · {quoted(time)}</small><span aria-hidden="true">↗</span></a></li>'
                for key, role, time, _ in group["sights"]
            )
            directory = (f'<details class="sight-index sheet"><summary>片区目录 <span>{len(items)} 处</span></summary>'
                         f'<ul>{index}</ul></details>')
            controls = self.turn_controls(track, "处景点", len(items))
        route = self.day_reference(day) if day else link("#extra-day", "看九天版走法")
        classes = "sight-group extra-sights" if group.get("extra_day") else "sight-group"
        backdrop = DAY_ART[day - 1][0] if day else "weihai"
        return (
            f'<section class="{classes}" id="{group_id}" data-scenery="{backdrop}"'
            f'{" data-sight-browser" if not self.lite else ""} aria-labelledby="{group_id}-title">'
            f'<header><div><h4 id="{group_id}-title">{quoted(group["title"])}</h4>{paragraph(group["caption"])}</div></header>'
            f'<div class="sight-toolbar">{route}{controls}</div>'
            f'<ul class="sight-grid" id="{track}" aria-labelledby="{group_id}-title">{join(items)}</ul>'
            f'{directory}</section>'
        )

    def place_routes(self):
        routes = []
        for number, day in self.calendar:
            ordered = list(EXTRA_STOPS) if number == EXTRA_KEY else []
            for item in day.get("items", []):
                start = item_start(item)
                for place_id, time in (
                    (item.get("from_id"), start),
                    (item.get("place_id"), start),
                    (item.get("to_id"), item.get("end") or start),
                ):
                    if place_id and (not ordered or ordered[-1][0] != place_id):
                        ordered.append((place_id, time))
            stops = []
            for place_id, time in ordered:
                place = self.places[place_id]
                clock = clock_face(time) if time else '<span class="event-clock">按当天安排</span>'
                stops.append(
                    f'<li class="index-stop" data-kind="{quoted(place["category"])}">'
                    f'<a href="{place_url(place_id)}">{clock}<span class="index-stop-dot" aria-hidden="true"></span>'
                    f'<strong>{quoted(place["name"])}</strong></a></li>'
                )
            routes.append(
                f'<ol class="index-stops" id="place-route-{number}" data-place-route="{number}" '
                f'tabindex="0" hidden>{"".join(stops)}</ol>'
            )
        return join(routes)

    def place_controls(self):
        options = join(
            f'<option value="{key}" data-day-name="{quoted(day["label"])}"{" hidden disabled" if key == EXTRA_KEY else ""}>'
            f'第 {6 if key == EXTRA_KEY else key} 天 · {quoted(day["label"])}</option>'
            for key, day in self.calendar
        )
        type_buttons = join(
            f'<button type="button" data-place-filter="{key}" aria-controls="place-results" '
            f'aria-pressed="{str(key == "all").lower()}">{label}</button>'
            for key, label in (("all", "全部"), ("sight", "景点"), ("stay", "住宿"), ("transport", "交通"), ("food", "美食"))
        )
        return (
            '<div class="place-controls js-only"><div class="form-field"><label for="place-query">搜全程地点</label>'
            '<div class="field-control search-field"><input class="field-value" id="place-query" type="search" '
            'placeholder="地名、酒店或车站"><i class="field-icon field-search" aria-hidden="true"></i>'
            '<button class="field-clear" id="place-query-clear" type="button" aria-label="清空搜索" hidden></button></div></div>'
            '<div class="form-field"><label id="place-day-label" for="place-day">按天查看</label>'
            '<div class="field-control select-field">'
            f'<select class="field-value" id="place-day"><option value="all">全程地点</option>{options}</select>'
            '<button class="field-value field-trigger" id="place-day-trigger" type="button" popovertarget="place-day-picker" '
            'aria-labelledby="place-day-label place-day-value" aria-expanded="false" hidden>'
            '<span id="place-day-value">全程地点</span></button><i class="field-icon field-chevron" aria-hidden="true"></i>'
            '<div class="field-popup field-options" id="place-day-picker" popover aria-labelledby="place-day-label" role="group" hidden></div>'
            '</div></div></div>'
            '<div class="place-types js-only" role="group" aria-label="筛选地点类型">' + type_buttons + '</div>'
        )

    def address_actions(self, place):
        address = place.get("address", "")
        copy = (
            f'<button class="chip js-only" type="button" data-copy="{quoted(address)}">'
            '<span data-copy-label>复制地址</span></button>'
        ) if address else ""
        maps = join(
            amap_link(entry["url"], f"place-{place['id']}" + (f"-{index}" if index else ""),
                      place["name"], address, city=place["area"].partition(" · ")[0])
            if urlsplit(entry["url"]).hostname == AMAP_HOST else external_links([entry])
            for index, entry in enumerate(place["links"])
        )
        return f'<div class="actions address-actions">{maps}{copy}</div>' if maps or copy else ""

    def place(self, place, region):
        original_note = place.get("note", "")
        extended_note = None
        if place["id"] == "wh-hotel":
            extended_note = original_note.replace("D4–D5 两晚", "D4–D6 三晚").replace("三间两晚 ¥1,560–2,880", "三间三晚 ¥2,340–4,320")
        note = plan_paragraph(original_note, nine=extended_note)
        place_id = place["id"]
        sources = self.evidence(place)
        if place_id == "church":
            sources = citation(CHURCH_REFERENCE, "青岛政务网 · 教堂资料") + sources
        details = f'<details class="place-note"><summary>现场提示与资料</summary><div>{note}<div class="actions">{sources}</div></div></details>' if note or sources else ""
        kind = place["category"]
        kind_label = quoted(KINDS.get(kind, kind))
        name = quoted(place["name"])
        area = quoted(place.get("area", ""))
        intro, reason = self.place_stories[place_id]
        photos = self.place_media.get(place_id, [])
        references = join(citation(photo.get("reference") or self.art[photo["art"]]["reference"], photo["caption"]) for photo in photos)
        photo_links = f'<details class="place-note photo-reference"><summary>实拍来源与视角</summary><div class="actions">{references}</div></details>' if references else ""
        return (
            f'<details class="place-entry" data-place-entry="{place_id}" data-kind="{quoted(kind)}" data-region="{region}">'
            f'<summary data-place-link="{place_url(place_id)}"><span>{name}</span><span class="place-entry-kind">{kind_label}</span></summary>'
            f'<article class="place-card" id="place-{place_id}"><h4 class="sr-only">{name}</h4>'
            f'<div class="place-facts"><p class="place-kind">{kind_label} · {area}</p>'
            f'{paragraph(intro, "place-intro")}<section class="place-reason"><h3>为什么选这里</h3>{paragraph(reason)}</section>'
            f'<section class="place-address"><h3>地址与导航</h3>{paragraph(place.get("address", ""), "address")}'
            f'{self.address_actions(place)}<p class="copy-status js-only" role="status" data-copy-status></p>'
            f'</section>{details}{photo_links}</div></article></details>'
        )

    def media_payload(self):
        photos, groups = {}, {}
        tiles = {} if self.lite else {name: index for index, name in enumerate(self.filmstrip["files"])}
        for place, records in self.place_media.items():
            if self.lite:
                if place not in LITE_PLACES:
                    continue
                records = records[:1]
            for index, record in enumerate(records):
                art_key = record.get("art")
                key = f"{place}-{index + 1}"
                entry = dict(record)
                entry.pop("original", None)
                if art_key:
                    art = self.art[art_key]
                    entry.setdefault("reference", art["reference"])
                    entry["illustration"] = True
                    source = self.art_path(art["file"])
                    if art_key not in self.embedded_art:
                        entry["src"] = self.asset_url(self.thumbnail(source) if self.lite else source)
                else:
                    source = self.edited_photo_path(record)
                    entry["src"] = self.asset_url(self.thumbnail(source) if self.lite else source)
                    entry.pop("file")
                    entry["illustration"] = True
                tile = tiles.get(source.relative_to(self.folder / "art").as_posix())
                if tile is not None:
                    entry["tile"] = tile
                photos[key] = entry
                groups.setdefault(place, []).append(key)
        filmstrip = None if self.lite else {
            "src": self.asset_url(self.art_path("place-filmstrip.webp")),
            "columns": self.filmstrip["columns"],
            "rows": self.filmstrip["rows"],
        }
        return {"places": groups, "photos": photos, "filmstrip": filmstrip}

    def place_directory(self):
        groups = {region: [] for region in PLACE_REGIONS}
        for place in self.places.values():
            city = place.get("area", "").partition(" · ")[0]
            region = city if city in groups else "出发与返程"
            groups[region].append(self.place(place, region))
        return join(
            f'<details class="place-group"><summary><span>{region}</span><span>{len(entries)} 处</span></summary>'
            f'<div class="place-group-entries">{join(entries)}</div></details>'
            for region, entries in groups.items() if entries
        )

    def planner(self):
        defaults = return_plan_values(self.route, self.activities)
        departure = defaults["departure"]
        buffers = join(
            f'<div class="form-field"><label for="buffer-{key}">{label}</label><div class="field-control buffer-input">'
            f'<input class="field-value" id="buffer-{key}" type="number" name="{key}" value="{defaults.get(key, 0)}"'
            f' inputmode="numeric" min="0" max="1439" aria-describedby="buffer-{key}-unit departure-buffer-error" required>'
            f'<span class="field-unit" id="buffer-{key}-unit">分钟</span></div></div>'
            for key, label in (("entry", "值机与安检"), ("ride", "去机场"), ("bags", "酒店退房取箱"))
        )
        clock_fields = join(
            f'<div class="form-field"><label for="departure-{part}">{label}</label><div class="clock-adjust">'
            f'<button type="button" data-clock-adjust="-1" aria-controls="departure-{part}" aria-label="{label}减一"></button>'
            f'<input class="field-value" id="departure-{part}" type="number" min="0" max="{maximum}" '
            f'inputmode="numeric" aria-describedby="departure-time-error" required>'
            f'<button type="button" data-clock-adjust="1" aria-controls="departure-{part}" aria-label="{label}加一"></button>'
            '</div></div>'
            for part, label, maximum in (("hour", "小时", 23), ("minute", "分钟", 59))
        )
        return (
            '<details class="sheet js-only return-planner" id="return-calculator"><summary>用票面时间算出门</summary>'
            '<div class="sheet-body"><p class="planner-note">按机票填写烟台起飞时间。计算后更新上面的出门时刻，并记住本机填写的时间和预留分钟数。</p>'
            '<form id="departure-form" class="departure-form">'
            '<div class="form-field"><label id="departure-label" for="departure">起飞时间</label><div class="field-control time-field">'
            f'<input class="field-value" id="departure" type="time" name="departure" value="{departure}" required>'
            '<button class="field-value field-trigger" id="departure-trigger" type="button" popovertarget="departure-picker" '
            f'aria-labelledby="departure-label departure-value" aria-expanded="false" hidden><span id="departure-value">{departure}</span></button>'
            '<i class="field-icon field-clock" aria-hidden="true"></i><i class="field-icon field-chevron" aria-hidden="true"></i></div></div>'
            '<div class="actions"><button class="button primary">计算</button>'
            '<button type="reset" class="chip">恢复示例</button></div>'
            f'<details class="planner-buffers"><summary>调整预留时间</summary><div>{buffers}'
            '<output class="field-error" id="departure-buffer-error" aria-live="polite"></output></div></details>'
            '<output id="departure-result" aria-live="polite"></output>'
            '<a class="text-action" href="#return-times-title" id="return-result-link" hidden>看已更新的返程时限</a>'
            '</form><form class="field-popup time-picker" id="departure-picker" popover aria-labelledby="departure-label" novalidate hidden>'
            f'<div class="clock-fields">{clock_fields}</div>'
            '<output id="departure-time-error" class="field-error" aria-live="polite"></output>'
            '<div class="clock-actions"><button type="submit" class="button primary">采用时间</button></div>'
            '</form></div></details>'
        )

    def returning(self):
        route = self.route
        ids = route["return_plan"]
        _, connection = self.activities[route["return_item_id"]]
        _, flight = self.activities[ids["departure_item_id"]]
        route_steps = join(
            f'<li>{link("#" + self.event_id(key), label, "return-point")}</li>'
            for key, label in (("d8-flight", "烟台"), ("d8-rail", "成都天府"), ("d8-home", "自贡"))
        )
        times = join(f'<div data-return-clock="{key}"><dt>{label}</dt><dd>{clock_face(stamp)}</dd></div>' for key, label, stamp in (
            ("bags", "酒店出发", item_start(connection)), ("ride", "预计到达", connection["end"]),
            ("departure", "示例起飞", item_start(flight))
        ))
        addresses = []
        for key, title in (("from_id", "上车点"), ("to_id", "到达点")):
            place = self.places[connection[key]]
            addresses.append(
                f'<div class="endpoint"><p class="endpoint-role">{title}</p><h4>{self.place_link(place["id"])}</h4>'
                f'{paragraph(place["address"], "address")}{self.address_actions(place)}'
                f'{self.day_meeting(len(self.days)) if key == "from_id" else ""}</div>'
            )
        limit = clock_face(connection["arrive_by"])
        alternatives = join(
            f'<li>{link(f"#{self.day_id(len(self.days))}--fallback-{index}", option["title"])}'
            f'{paragraph(option["trigger"], "muted")}</li>'
            for index, option in enumerate(self.days[-1].get("alternatives", []), 1)
        )
        return (
            '<div class="return-grid"><section class="return-main" aria-labelledby="return-times-title">'
            '<h3 class="subhead" id="return-times-title">航段与时限</h3>'
            f'<div class="return-ticket"><ol aria-label="返程换乘顺序">{route_steps}</ol>'
            f'<p class="return-limit"><span data-return-limit-label>{quoted(connection["arrive_label"])}</span>'
            f'<strong data-return-limit>{limit}</strong></p>'
            f'<dl class="return-times">{times}</dl><p class="ticket-note">这组钟点按 {clock_face(item_start(flight))} 起飞示例倒推，订票后用实际航班重算。</p></div></section>'
            '<section class="endpoints" id="return-addresses" aria-labelledby="return-addresses-title">'
            '<h3 class="subhead" id="return-addresses-title">接驳地址</h3>'
            f'{"".join(addresses)}'
            f'<div class="return-extra">{link("#" + self.event_id(route["return_item_id"]), "看酒店送机步骤")}'
            f'{link("#" + self.event_id("d8-rail"), "看天府空铁换乘")}</div></section>{self.planner()}</div>'
            f'<details class="sheet return-options" id="return-options"><summary>主路接不上时怎么改</summary>'
            f'<ul class="return-choice-list">{alternatives}</ul></details>'
        )

    @staticmethod
    def row_amount(row, size):
        count = size if row["basis"] == "per_person" else row.get("quantity", 1)
        return float(row["amount"]) * count, float(row.get("amount_max", row["amount"])) * count

    def budget(self):
        rows = [row for row in self.route["budget"] if row["status"] != "pending"]
        sizes = (5, 6)
        totals = {size: tuple(map(sum, zip(*(self.row_amount(row, size) for row in rows)))) for size in sizes}
        initial = self.trip["travelers"]
        low, high = totals[initial]
        start_total = f"¥{low:,.0f}–{high:,.0f}"
        groups = {row_id: key for _, key, ids in BUDGET_GROUPS for row_id in ids}
        amounts = {key: 0 for _, key, _ in BUDGET_GROUPS}
        amounts["other"] = 0
        for row in rows:
            amounts[groups.get(row["id"], "other")] += self.row_amount(row, initial)[1]
        labels = [(label, key) for label, key, _ in BUDGET_GROUPS]
        if any(row["id"] not in groups for row in rows):
            labels.append(("其他", "other"))
        extra_only = ' data-nine-only hidden'
        bar = join(
            f'<span data-budget-share="{key}" style="flex-grow:{amounts[key]}"{extra_only if key == "extra" else ""}></span>'
            for _, key in labels
        )
        legend = join(
            f'<div data-budget-total="{key}"{extra_only if key == "extra" else ""}><dt>{label}</dt><dd>¥{amounts[key]:,.0f}</dd></div>'
            for label, key in labels
        )
        numbers = join(
            f'<label><input type="radio" name="budget-people" value="{size}"{" checked" if size == initial else ""}><span>{size} 人</span></label>'
            for size in sizes
        )
        costs = join(
            f'<li id="budget-{self.key}--{row["id"]}" data-budget-group="{groups.get(row["id"], "other")}"'
            f'{extra_only if row == EXTRA_COST else ""}><span>{plan_text(row["label"])}</span>'
            f'<strong>¥{self.row_amount(row, initial)[0]:,.0f}–{self.row_amount(row, initial)[1]:,.0f}</strong>'
            f'<div>{plan_paragraph(row.get("note", ""))}{self.actions(row)}</div></li>'
            for row in (*rows, EXTRA_COST)
        )
        return (
            '<section class="budget" id="trip-budget" aria-labelledby="budget-title">'
            f'<header class="prep-module-head"><h3 class="subhead" id="budget-title">全队预算</h3>'
            f'<fieldset class="budget-switch js-only"><legend class="sr-only">同行人数</legend>{numbers}</fieldset></header>'
            f'<p id="budget-summary" aria-live="polite">{start_total}</p>'
            f'<p class="budget-caption"><span>人均 <b id="budget-average">¥{low / initial:,.0f}–{high / initial:,.0f}</b></span>'
            f'{variant("八天主线 · 人民币估算", "九天方案 · 人民币估算")}</p>'
            f'<p class="budget-bar-label">预算上限构成</p><div class="budget-bar" aria-hidden="true">{bar}</div>'
            f'<dl class="budget-key">{legend}</dl>'
            '<p class="extra-budget" data-nine-only hidden>已计入威海加住一晚和当天开销，机票及接驳改订价差按实际票面另算。</p>'
            f'<details class="sheet budget-details" id="route-{self.key}--budget"><summary>看每项费用</summary>'
            f'<div class="sheet-body"><ul class="budget-list">{costs}</ul></div></details></section>'
        )

    def prep(self):
        task_steps = {key: ids[0] for _, _, ids in BOOKING_STEPS for key in ids}
        first_steps = join(
            f'<li data-booking-step="{ids[0]}" data-task-count="{len(ids)}">'
            f'<a href="#task-{self.key}--{ids[0]}"><span class="booking-dot" aria-hidden="true"></span>'
            f'<span><strong>{label}</strong><small>{plan_text(hint)}</small></span>'
            f'<span class="booking-count js-only" aria-label="已完成 0 项，共 {len(ids)} 项">0/{len(ids)}</span></a></li>'
            for label, hint, ids in BOOKING_STEPS
        )
        tasks = join(
            f'<li id="task-{self.key}--{task["id"]}"><label>'
            f'<input class="js-only" type="checkbox" data-task-step="{task_steps.get(task["id"], "")}" '
            f'data-check="{self.key}--{task["id"]}"><span>{plan_text(task["label"])}</span></label>'
            f'{self.field_steps(task)}{plan_paragraph(task["detail"], "activity-context")}{self.actions(task)}</li>'
            for task in self.route["tasks"]
        )
        tips = join(
            f'<details class="sheet"><summary>{quoted(tip["title"])}</summary><div class="sheet-body">'
            f'{plan_paragraph(tip["text"])}{self.actions(tip)}</div></details>'
            for tip in self.spec["tips"] if tip["category"] in ("季节", "交通", "住宿", "途中")
        )
        size = len(self.route["tasks"])
        check = (
            '<section class="booking" aria-labelledby="booking-title">'
            '<header class="prep-module-head"><h3 class="subhead" id="booking-title">预订顺序</h3>'
            f'<output id="check-count" class="js-only">0/{size}</output></header>'
            f'<progress id="prep-progress" class="prep-progress js-only" max="{size}" value="0" aria-label="预订与出发进度"></progress>'
            f'<ol class="booking-track">{first_steps}</ol>'
            f'<details id="route-{self.key}--tasks" class="sheet checklist"><summary>预订与出发清单</summary><ul>{tasks}</ul></details></section>'
        )
        return (
            f'<div class="prep-grid">{check}{self.budget()}</div>',
            '<section class="prep-tips" aria-labelledby="prep-tips-title">'
            '<h3 class="subhead" id="prep-tips-title">出行提示</h3>'
            f'<div class="compact-tips">{tips}</div></section>'
        )

    def prep_plates(self):
        plates = (
            ("packing", "证件随身带，海边穿的防风外层放箱顶。"),
            ("station", "青岛站和青岛北站分开核对，两车都按票面发定位。"),
        )
        return join(f'<div>{self.image(key, caption_name=False)}{paragraph(copy)}</div>' for key, copy in plates)

    def source_list(self):
        credits = []
        for art in self.art.values():
            raw = link(art["reference"], art["credit"], "text-action", ' target="_blank" rel="noopener noreferrer"')
            license_link = link(art["license"], "参考图许可", "source-link") if art.get("license") else ""
            credits.append(f'<li><b>{quoted(art["name"])}</b> {raw} {license_link}</li>')
        rock_credit = link("https://www.pexels.com/photo/rocks-on-sea-shore-17538315/", "lee starry · Pexels", "text-action",
                           ' target="_blank" rel="noopener noreferrer"')
        credits.append(f'<li><b>海岸装饰</b> 威海岩岸 {rock_credit} · 回澜阁参考栈桥封面实拍。</li>')
        verified = join(
            f'<li id="source-{key}"><a href="{quoted(entry["url"])}" target="_blank" rel="noopener noreferrer">{quoted(entry["title"])}</a>'
            f'{paragraph(entry.get("note", ""))}</li>'
            for key, entry in self.sources.items()
        )
        return f'<h3>据实拍生成的插图</h3><ul class="source-credits">{"".join(credits)}</ul><h3>出行原始资料</h3><ol class="list-sources">{verified}</ol>'

    def offline_options(self):
        if not self.downloads:
            return "", ""
        shortcut = link("#offline-downloads", "保存离线版")
        downloads = join(
            f'<a class="text-action" href="{path}" download="胶东海岸路书-{label}.html">'
            f'<strong>{label}</strong><span>{size / 1_000_000:.1f} MB · {detail}</span></a>'
            for (path, size), (label, detail) in zip(self.downloads, (
                ("轻量版", "每日路线、地址和精选插图"),
                ("全图版", "含各地点的多视角图集"),
            ))
        )
        options = (
            '<details class="sheet offline-downloads" id="offline-downloads"><summary>选择离线版本</summary>'
            f'<div class="offline-options">{downloads}</div></details>'
        )
        return shortcut, options

    def render(self):
        snapshot = deepcopy(self.spec)
        snapshot["places"] = list(self.places.values())
        snapshot["trip"].pop("cover", None)
        snapshot["trip"].pop("scenes", None)
        for day in snapshot["routes"][0]["days"]:
            day.pop("photo", None)
        snapshot["nearby_sights"] = {
            day: [row[0] for row in rows] for day, rows in self.sights["day_choices"].items()
        }
        snapshot["extra_day"] = {
            "main": [place for place, _ in EXTRA_STOPS], "alternate": ["maotou-hill", "wh-museum"],
            "budget": EXTRA_COST,
        }
        snapshot["tips"] = [tip for tip in snapshot["tips"] if tip["category"] not in ("使用", "图源")]
        texture = self.asset_url(self.folder / "art" / "navigation.webp")
        ornaments = self.asset_url(self.folder / "art" / "marginalia.webp")
        font = self.asset_url(self.folder / "fonts" / "noto-serif-sc.woff2")
        styles = (
            f'@font-face{{font-family:"Roadbook Song";src:url("{font}") format("woff2");'
            'font-weight:400 700;font-style:normal;font-display:swap}\n'
            f':root{{--motifs:url("{texture}");--ornaments:url("{ornaments}")}}\n'
        ) + "\n".join(
            (self.folder / name).read_text(encoding="utf-8")
            for name in ("style.css", "atlas.css", "gallery.css", "directory.css", "steps.css", "phone.css", "controls.css", "amap.css")
        )
        script = "\n".join(
            (self.folder / name).read_text(encoding="utf-8") for name in ("browse.js", "controls.js", "app.js", "atlas.js", "amap.js")
        )
        if "</style" in styles.lower() or "</script" in script.lower():
            raise ValueError("内嵌样式与脚本应为完整源文件")
        template = Template((self.folder / "index.html").read_text(encoding="utf-8"))
        coast = json_for_script({"window": MAP_WINDOW, "coast": self.coastline})
        title = quoted(self.trip["title"])
        cover_title = title.replace("沿着胶东海岸", "<span>沿着</span>胶东海岸")
        preload = ""
        if self.downloads:
            cover_source = self.asset_url(self.art_path(self.art["qingdao"]["file"]))
            portrait_source = self.asset_url(self.art_path("qingdao-phone.webp"))
            preload = (
                f'<link rel="preload" as="image" href="{quoted(portrait_source)}" fetchpriority="high" '
                f'media="{COVER_PORTRAIT_MEDIA}">'
                f'<link rel="preload" as="image" href="{quoted(cover_source)}" fetchpriority="high" '
                f'media="not {COVER_PORTRAIT_MEDIA}">'
            )
        offline, offline_options = self.offline_options()
        prep, prep_tips = self.prep()
        return template.substitute(
            title=title, cover_title=cover_title, intro=quoted(self.trip["summary"]), preload=preload, offline=offline,
            edition=' data-edition="lite"' if self.lite else "",
            offline_options=offline_options, edition_note="<span>轻量离线版</span>" if self.lite else "",
            trip_duration=variant("8 天 7 晚", "9 天 8 晚"),
            cover_action=variant("看八天行程", "看九天行程"),
            city_nights=variant("青岛 3 晚 · 威海 2 晚 · 烟台 2 晚", "青岛 3 晚 · 威海 3 晚 · 烟台 2 晚"),
            lodging_nights=variant("3 间 × 7 晚", "3 间 × 8 晚"),
            return_day=day_label(len(self.days), "看第 {} 天"),
            notice=quoted(self.trip["notice"]), styles=styles, script=script,
            font_license=(self.folder / "fonts" / "OFL.txt").read_text(encoding="utf-8"),
            hero=self.image("qingdao", cover=True), stops=self.stops(), days=self.day_tabs(), chapters=self.chapters(),
            atlas=self.atlas_pages(), pins=self.map_pins(), coast=coast, scenes=self.scenes(),
            schedules=join(self.schedule(n, day) + (self.extra_day() if n == 5 else "") for n, day in enumerate(self.days, 1)),
            food=self.food(), food_tip=self.food_tip(),
            place_atlas=self.place_atlas(), place_routes=self.place_routes(), place_controls=self.place_controls(),
            places=self.place_directory(), place_total=len(self.places), sight_total=self.sight_count, returning=self.returning(),
            prep=prep, prep_tips=prep_tips, packing=self.prep_plates(),
            sources=self.source_list(), data=json_for_script(snapshot), place_media=json_for_script(self.media_payload()),
        )
