"""Built-in Taiwan county/city and township/district names for shipping forms.

The English and Traditional Chinese names are stored as Python constants so the
address picker works without a third-party data file or a network lookup.
"""

# Each line is an English display name and its Traditional Chinese equivalent.
# Rural counties naturally contain townships and county-administered cities.
_LOCATION_ROWS = {
    'Taipei City': ('臺北市', '''Zhongzheng|中正區; Datong|大同區; Zhongshan|中山區; Songshan|松山區; Daan|大安區; Wanhua|萬華區; Xinyi|信義區; Shilin|士林區; Beitou|北投區; Neihu|內湖區; Nangang|南港區; Wenshan|文山區'''),
    'Keelung City': ('基隆市', '''Renai|仁愛區; Xinyi|信義區; Zhongzheng|中正區; Zhongshan|中山區; Anle|安樂區; Nuannuan|暖暖區; Qidu|七堵區'''),
    'New Taipei City': ('新北市', '''Wanli|萬里區; Jinshan|金山區; Banqiao|板橋區; Xizhi|汐止區; Shenkeng|深坑區; Shiding|石碇區; Ruifang|瑞芳區; Pingxi|平溪區; Shuangxi|雙溪區; Gongliao|貢寮區; Xindian|新店區; Pinglin|坪林區; Wulai|烏來區; Yonghe|永和區; Zhonghe|中和區; Tucheng|土城區; Sanxia|三峽區; Shulin|樹林區; Yingge|鶯歌區; Sanchong|三重區; Xinzhuang|新莊區; Taishan|泰山區; Linkou|林口區; Luzhou|蘆洲區; Wugu|五股區; Bali|八里區; Tamsui|淡水區; Sanzhi|三芝區; Shimen|石門區'''),
    'Taoyuan City': ('桃園市', '''Taoyuan|桃園區; Zhongli|中壢區; Daxi|大溪區; Yangmei|楊梅區; Luzhu|蘆竹區; Dayuan|大園區; Guishan|龜山區; Bade|八德區; Longtan|龍潭區; Pingzhen|平鎮區; Xinwu|新屋區; Guanyin|觀音區; Fuxing|復興區'''),
    'Hsinchu City': ('新竹市', '''East District|東區; North District|北區; Xiangshan|香山區'''),
    'Hsinchu County': ('新竹縣', '''Zhubei|竹北市; Hukou|湖口鄉; Xinfeng|新豐鄉; Xinpu|新埔鎮; Guanxi|關西鎮; Qionglin|芎林鄉; Baoshan|寶山鄉; Zhudong|竹東鎮; Wufeng|五峰鄉; Hengshan|橫山鄉; Jianshi|尖石鄉; Beipu|北埔鄉; Emei|峨眉鄉'''),
    'Miaoli County': ('苗栗縣', '''Miaoli|苗栗市; Yuanli|苑裡鎮; Tongxiao|通霄鎮; Zhunan|竹南鎮; Toufen|頭份市; Houlong|後龍鎮; Zhuolan|卓蘭鎮; Dahu|大湖鄉; Gongguan|公館鄉; Tongluo|銅鑼鄉; Sanyi|三義鄉; Xihu|西湖鄉; Touwu|頭屋鄉; Zaoqiao|造橋鄉; Sanwan|三灣鄉; Nanzhuang|南庄鄉; Shitan|獅潭鄉; Taian|泰安鄉'''),
    'Taichung City': ('臺中市', '''Central District|中區; East District|東區; South District|南區; West District|西區; North District|北區; Beitun|北屯區; Xitun|西屯區; Nantun|南屯區; Taiping|太平區; Dali|大里區; Wufeng|霧峰區; Wuri|烏日區; Fengyuan|豐原區; Houli|后里區; Shigang|石岡區; Dongshi|東勢區; Heping|和平區; Xinshe|新社區; Tanzi|潭子區; Daya|大雅區; Shengang|神岡區; Dadu|大肚區; Longjing|龍井區; Shalu|沙鹿區; Wuqi|梧棲區; Qingshui|清水區; Dajia|大甲區; Waipu|外埔區; Da'an|大安區'''),
    'Changhua County': ('彰化縣', '''Changhua|彰化市; Lukang|鹿港鎮; Hemei|和美鎮; Xihu|溪湖鎮; Tianzhong|田中鎮; Beidou|北斗鎮; Yuanlin|員林市; Xizhou|溪州鄉; Tianwei|田尾鄉; Puxin|埔心鄉; Yongjing|永靖鄉; Shetou|社頭鄉; Ershui|二水鄉; Erlin|二林鎮; Dacun|大村鄉; Puyan|埔鹽鄉; Pitou|埤頭鄉; Fangyuan|芳苑鄉; Dacheng|大城鄉; Zhutang|竹塘鄉; Xianxi|線西鄉; Shengang|伸港鄉; Xiushui|秀水鄉; Huatan|花壇鄉; Fuxing|福興鄉; Fenyuan|芬園鄉'''),
    'Nantou County': ('南投縣', '''Nantou|南投市; Puli|埔里鎮; Caotun|草屯鎮; Zhushan|竹山鎮; Jiji|集集鎮; Mingjian|名間鄉; Lugu|鹿谷鄉; Zhongliao|中寮鄉; Yuchi|魚池鄉; Guoxing|國姓鄉; Shuili|水里鄉; Xinyi|信義鄉; Renai|仁愛鄉'''),
    'Yunlin County': ('雲林縣', '''Douliu|斗六市; Dounan|斗南鎮; Huwei|虎尾鎮; Xiluo|西螺鎮; Tuku|土庫鎮; Beigang|北港鎮; Gukeng|古坑鄉; Dapi|大埤鄉; Citong|莿桐鄉; Linnei|林內鄉; Er Lun|二崙鄉; Lunbei|崙背鄉; Mailiao|麥寮鄉; Dongshi|東勢鄉; Baoliao|褒忠鄉; Taixi|臺西鄉; Yuanchang|元長鄉; Sihu|四湖鄉; Kouhu|口湖鄉; Shuilin|水林鄉'''),
    'Chiayi City': ('嘉義市', '''East District|東區; West District|西區'''),
    'Chiayi County': ('嘉義縣', '''Taibao|太保市; Puzi|朴子市; Budai|布袋鎮; Dalin|大林鎮; Minxiong|民雄鄉; Xikou|溪口鄉; Xingang|新港鄉; Liujiao|六腳鄉; Dongshi|東石鄉; Yizhu|義竹鄉; Lucao|鹿草鄉; Shuishang|水上鄉; Zhongpu|中埔鄉; Zhuqi|竹崎鄉; Meishan|梅山鄉; Fanlu|番路鄉; Dapu|大埔鄉; Alishan|阿里山鄉'''),
    'Tainan City': ('臺南市', '''Central West District|中西區; East District|東區; South District|南區; North District|北區; Anping|安平區; Annan|安南區; Yongkang|永康區; Guiren|歸仁區; Xinhua|新化區; Zuozhen|左鎮區; Yujing|玉井區; Nanxi|楠西區; Nanhua|南化區; Rende|仁德區; Guanmiao|關廟區; Longqi|龍崎區; Guantian|官田區; Madou|麻豆區; Jiali|佳里區; Xigang|西港區; Qigu|七股區; Jiangjun|將軍區; Xuejia|學甲區; Beimen|北門區; Xinying|新營區; Houbi|後壁區; Baihe|白河區; Dongshan|東山區; Liujia|六甲區; Xiaying|下營區; Liuying|柳營區; Yanshui|鹽水區; Shanhua|善化區; Danei|大內區; Shanshang|山上區; Xinshi|新市區; Anding|安定區'''),
    'Kaohsiung City': ('高雄市', '''Xinxing|新興區; Qianjin|前金區; Lingya|苓雅區; Yancheng|鹽埕區; Gushan|鼓山區; Qijin|旗津區; Qianzhen|前鎮區; Sanmin|三民區; Zuoying|左營區; Nanzi|楠梓區; Xiaogang|小港區; Fengshan|鳳山區; Linyuan|林園區; Daliao|大寮區; Dashu|大樹區; Dashan|大社區; Renwu|仁武區; Niaosong|鳥松區; Gangshan|岡山區; Qiaotou|橋頭區; Yanchao|燕巢區; Tianliao|田寮區; Alian|阿蓮區; Luzhu|路竹區; Hunei|湖內區; Qieding|茄萣區; Yong'an|永安區; Mituo|彌陀區; Ziguan|梓官區; Qishan|旗山區; Meinong|美濃區; Liugui|六龜區; Jiaxian|甲仙區; Shanlin|杉林區; Neimen|內門區; Maolin|茂林區; Taoyuan|桃源區; Namaxia|那瑪夏區'''),
    'Pingtung County': ('屏東縣', '''Pingtung|屏東市; Chaozhou|潮州鎮; Donggang|東港鎮; Hengchun|恆春鎮; Wandan|萬丹鄉; Changzhi|長治鄉; Linluo|麟洛鄉; Jiuru|九如鄉; Ligang|里港鄉; Yanpu|鹽埔鄉; Gaoshu|高樹鄉; Jiadong|佳冬鄉; Xinpi|新埤鄉; Zhutian|竹田鄉; Neipu|內埔鄉; Linbian|林邊鄉; Nanzhou|南州鄉; Fangliao|枋寮鄉; Liuqiu|琉球鄉; Checheng|車城鄉; Manzhou|滿州鄉; Fangshan|枋山鄉; Chunri|春日鄉; Shizi|獅子鄉; Mudan|牡丹鄉; Sandimen|三地門鄉; Wutai|霧臺鄉; Majia|瑪家鄉; Taiwu|泰武鄉; Laiyi|來義鄉; Wanluan|萬巒鄉; Kanding|崁頂鄉; XinYuan|新園鄉'''),
    'Yilan County': ('宜蘭縣', '''Yilan|宜蘭市; Luodong|羅東鎮; Su'ao|蘇澳鎮; Toucheng|頭城鎮; Jiaoxi|礁溪鄉; Zhuangwei|壯圍鄉; Yuanshan|員山鄉; Dongshan|冬山鄉; Wujie|五結鄉; Sanxing|三星鄉; Datong|大同鄉; Nanao|南澳鄉'''),
    'Hualien County': ('花蓮縣', '''Hualien|花蓮市; Fenglin|鳳林鎮; Yuli|玉里鎮; Xincheng|新城鄉; Ji'an|吉安鄉; Shoufeng|壽豐鄉; Guangfu|光復鄉; Fengbin|豐濱鄉; Ruisui|瑞穗鄉; Fuli|富里鄉; Xiulin|秀林鄉; Wanrong|萬榮鄉; Zhuoxi|卓溪鄉'''),
    'Taitung County': ('臺東縣', '''Taitung|臺東市; Chenggong|成功鎮; Guanshan|關山鎮; Beinan|卑南鄉; Ludao|綠島鄉; Lanyu|蘭嶼鄉; Chishang|池上鄉; Donghe|東河鄉; Changbin|長濱鄉; Luye|鹿野鄉; Yanping|延平鄉; Haiduan|海端鄉; Daren|達仁鄉; Jinfeng|金峰鄉; Taimali|太麻里鄉; Dawu|大武鄉'''),
    'Penghu County': ('澎湖縣', '''Magong|馬公市; Huxi|湖西鄉; Baisha|白沙鄉; Xiyu|西嶼鄉; Wang'an|望安鄉; Qimei|七美鄉'''),
    'Kinmen County': ('金門縣', '''Jincheng|金城鎮; Jinsha|金沙鎮; Jinhu|金湖鎮; Jinning|金寧鄉; Lieyu|烈嶼鄉; Wuqiu|烏坵鄉'''),
    'Lienchiang County': ('連江縣', '''Nangan|南竿鄉; Beigan|北竿鄉; Juguang|莒光鄉; Dongyin|東引鄉'''),
}


TAIWAN_LOCATIONS = {}
for _city_en, (_city_zh, _district_text) in _LOCATION_ROWS.items():
    _districts = []
    for _entry in _district_text.replace('\n', ' ').split(';'):
        _entry = _entry.strip()
        if not _entry:
            continue
        _name_en, _name_zh = _entry.split('|', 1)
        # A few entries include a category word to distinguish similarly named
        # county townships; use the locality name as its stored form.
        _districts.append((_name_en.strip(), _name_zh.strip()))
    TAIWAN_LOCATIONS[_city_en] = {'zh': _city_zh, 'en': _city_en, 'districts': tuple(_districts)}

CITY_CHOICES_EN = tuple((name, f"{data['en']} / {data['zh']}") for name, data in TAIWAN_LOCATIONS.items())
CITY_CHOICES_ZH = tuple((name, f"{data['zh']} / {data['en']}") for name, data in TAIWAN_LOCATIONS.items())


def district_choices(city, language='zh-hant'):
    """Return bilingual (or language-first) choices for the selected city."""
    data = TAIWAN_LOCATIONS.get(city)
    if not data:
        return ()
    if language == 'en':
        return tuple((name_en, f'{name_en} / {name_zh}') for name_en, name_zh in data['districts'])
    return tuple((name_en, f'{name_zh} / {name_en}') for name_en, name_zh in data['districts'])


def postal_code_for(city, district):
    """Return the district's three-digit postal code, when available."""
    from .taiwan_postal_codes import POSTAL_CODES

    data = TAIWAN_LOCATIONS.get(city)
    if not data:
        return ''
    district_zh = dict(data['districts']).get(district, '')
    return POSTAL_CODES.get(data['zh'] + district_zh, '')


def districts_for_city(city, language='zh-hant'):
    """JSON-ready district records used by the dependent dropdown endpoint."""
    data = TAIWAN_LOCATIONS.get(city)
    if not data:
        return []
    return [
        {'value': name_en, 'label': f'{name_en} / {name_zh}' if language == 'en' else f'{name_zh} / {name_en}',
         'postal_code': postal_code_for(city, name_en)}
        for name_en, name_zh in data['districts']
    ]
