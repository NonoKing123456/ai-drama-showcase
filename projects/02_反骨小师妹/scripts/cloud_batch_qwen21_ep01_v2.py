#!/usr/bin/env python3
"""
《反骨小师妹》EP.01 Qwen-Image 2.1 终极批产脚本 v2（晴空/雷劫双天气同建筑 + 85mm 浅景深 + 防剧透系统）
- 第一、二、四幕 (S01–S13, S22–S28): 明媚晴空仙宗日光版 ENV_*_DAY
- 第三幕高潮 (S14–S19): 同建筑暗黑劫云版 ENV_*_RICH（仙尊动怒天色骤暗，天劫散去再放晴！）
"""
import argparse, json, random, time, urllib.request

API = "http://127.0.0.1:6006"
TURBO_SIGMAS = "1.0, 0.978453, 0.95418, 0.926626, 0.89508, 0.845148, 0.704534, 0.414568, 0"

ASSETS = {
    "D0":   "ENV_0_DAY.png",
    "D180": "ENV_180_DAY.png",
    "D90":  "ENV_90_DAY.png",
    "R0":   "ENV_0_RICH.png",
    "R180": "ENV_180_RICH.png",
    "R90":  "ENV_90_RICH.png",
    "JL":   "CHAR_JL_姜离_四视图.png",
    "SQH":  "CHAR_SQH_沈清寒_四视图.png",
    "SWE":  "CHAR_SWE_苏婉儿_四视图.png",
    "SYSB": "SYS_BLANK.png",
    "SYSF": "ASSET_SYS_UI_天道破防系统.jpg",
}

DAY_S = (
    "顶级唯美2.5D国风半厚涂与现代工笔细描融合的红果轻喜仙侠漫剧9:16竖屏电影静帧，"
    "明媚清透温暖的仙宗白日晨光、澄澈天青蓝晴空与洁白仙云、低饱和高级莫兰迪天青白玉与古鎏金色调，"
    "9.5头身精致BJD东方建模脸，哑光奶油瓷肌，丝绸玉石材质清晰，仙气明快，无水印。"
)

STORM_S = (
    "顶级唯美2.5D国风半厚涂与现代工笔细描融合的红果精品仙侠漫剧9:16竖屏高燃电影静帧，"
    "浓郁深邃的墨青暴风劫云与暖金火光强烈冷暖对比、低饱和高级莫兰迪玄墨青灰白玉与古鎏金色调，"
    "9.5头身精致BJD东方建模脸，哑光奶油瓷肌，电影级戏剧压迫光影，无水印。"
)

SHOTS = [
    # ===== 第一幕：黄金开场钩子（明媚晴空仙宗大典 · DAY） =====
    ("S01", "冰剑悬鼻_90度全景起势", ["D90", "JL", "SQH"], "DAY",
     "{S} 35mm人眼平视中全景（1:1真实人体与建筑尺度），明媚晴空下的仙宗大殿侧廊、长幡、青绿远山与地面30cm倒地冒烟青铜香炉及散落黑香灰严格延续<image1>。"
     "两位角色双脚稳稳踩在同一洒满阳光的平整白玉石板地面上、男高女娇身高比例真实自然："
     "左侧中景，霜白淡金长袍银发束青玉莲冠剑尊（严格采用<image3>）负手冷立，雪白袍角沾着一抹刺眼黑灰，冷眼直视右侧；"
     "右侧中景，玄黑暗朱砂短装过膝长靴少女（严格采用<image2>）挺直脊背立于倒地香炉旁迎面对峙；"
     "一柄晶莹冰蓝长剑水平悬停两人之间、剑尖直指少女鼻尖30厘米处泛着淡蓝寒雾。"),
    ("S02", "沾灰袍角_仰拍宣判", ["D0", "SQH"], "DAY",
     "{S} 50mm人眼微仰膝上中近景（浅景深虚化背景），背景柔和虚化延续<image1>明媚晴空下的宏伟仙宗主殿飞檐、左右分立的雕龙石柱与白玉护栏（人物头顶正后方留白晴空与远殿，严禁石柱长在头顶正中）。"
     "画面中央唯一男性角色：清冷孤傲的银发束青玉莲冠剑尊（严格采用<image2>）挺拔站立，雪白长袍下摆一侧沾染明显黑灰，"
     "他右手微抬优雅控剑，冰蓝凤眸冷冽俯视镜头，霜白宽袖与银发随晨风轻扬。"),
    ("S03", "移焦亮金瞳_系统绑定光幕", ["D180", "JL", "SYSB"], "DAY",
     "{S} 85mm长焦f/1.4大光圈浅景深胸上近景，背景强烈虚化为<image1>明媚晴空青绿远山与柔和云雾光斑。"
     "画面右侧极近前景斜入一截虚化冰蓝剑锋；焦点锐利锁死中左景唯一少女（严格采用<image2>高马尾古铜发簪与玄黑暗朱砂劲装），"
     "她正抬起琥珀狐狸美眸眼底掠过灵动狡黠金芒，唇角微勾；"
     "画面左上方半空以3D斜透视悬浮着一块半透明玄黑鎏金玉简全息系统面板（严格延续<image3>边框风格），"
     "面板内清晰发光显示两行中文：「【天道破防系统】」和「绑定成功 · 激怒大佬返现修为！」（绝不出现99999或筑基字样），暖金光晕柔柔映亮她侧脸与发丝。"),
    ("S04", "偏头毒舌_荷式歪斜近景", ["D180", "JL"], "DAY",
     "{S} 85mm人像大光圈10度荷式微斜胸上近景，背景柔和虚化延续<image1>晴空青松、长幡与云雾仙峰光斑。"
     "画面严格只有唯一少女（严格采用<image2>高马尾暗红丝带、古铜发簪与玄黑暗朱砂劲装），"
     "右侧前景边缘虚化停着一截冰蓝剑锋，她双臂自然垂侧不碰剑锋，刻意微微侧偏精致小脸避开剑尖，挑起一侧细眉，琥珀眼眸狡黠上下打量画外仙尊，唇角挂着俏皮反骨歪笑。"),

    # ===== 第二幕：委屈积攒 + 物证打脸 + 初次破防（明媚晴空 · DAY） =====
    ("S05", "绿茶告状_侧面双人起势", ["D90", "SWE", "SQH"], "DAY",
     "{S} 50mm人眼平视双人中景（真实1:1身高比例与同一地面空间），背景柔和浅景深延续<image1>明媚晴空下的仙宗殿廊、雕龙石柱、长幡与青绿远山。"
     "左侧，冷峻银发霜白长袍剑尊（严格采用<image3>）侧身冷立，雪白袍角沾黑灰；"
     "右侧，烟藕粉月白莲花仙裙师姐（严格采用<image2>）手持洁白丝帕、盈盈微倾身靠近仙尊，面上垂眸楚楚可怜状告状，眼波暗藏阴狠余光斜睨画外右侧。"),
    ("S06", "台下群嘲_人眼高度弟子群像", ["D180"], "DAY",
     "{S} 50mm人眼平视中远景（真实人体尺度，严禁高空航拍俯瞰小人国），背景延续<image1>晴空下的汉白玉广场、雕龙石柱、蓝金长幡与远方青绿仙峰。"
     "广场中景二十余名统一月白道袍的年轻男女太清外门弟子正纷纷抬头望向高台方向，交头接耳面露轻蔑嗤笑，前排两三名弟子抬手朝高台方向指指点点，日光清透明亮。"),
    ("S07", "粉鞋沾灰_极低贴地物证", ["D90", "SWE"], "DAY",
     "{S} 极低贴地微距特写，严禁出现任何人脸或上半身！严格裁切于脚踝以下局部："
     "洒满明媚日光的光滑汉白玉石板地面上，一截烟藕粉月白莲花暗绣长裙下摆（参考<image2>）下方，完整露出一只精致的淡烟粉色绣花真丝高跟绣鞋，"
     "粉嫩洁净的鞋尖表面赫然刺眼地沾着一撮乌黑散落的香灰颗粒，景深极浅。"),
    ("S08", "抱胸指鞋_180度反打中近景", ["D180", "JL"], "DAY",
     "{S} 85mm浅景深反打腰上中近景，背景柔和虚化延续<image1>晴空青松、蓝金长幡与远方青绿仙山（严禁拍出航拍小人国）。"
     "画面唯一少女（严格采用<image2>高马尾古铜发簪与玄黑暗朱砂短装）慵懒抱臂，右手抬起食指指向画面下方偏左方向，琥珀美眸满含捉弄与讽刺，唇角轻扬。"),
    ("S09", "绿茶僵笑_85mm浅景深特写", ["D0", "SWE"], "DAY",
     "{S} 85mm f/1.4人像大光圈极致浅景深胸上正脸特写，背景完全强烈虚化为<image1>明媚晴空下的温润暖金建筑光斑与青绿山色。"
     "画面唯一女性角色：烟藕粉月白莲花仙裙师姐（严格采用<image2>珍珠粉莲发钗与精致BJD建模脸），"
     "她脸上还残留半秒前的温柔假笑，但双眸骤然收紧泛起一丝被当场戳穿的惊慌与僵硬，空气碎发与哑光瓷肌通透。"),
    ("S10", "拍灰毒舌_45度斜角逼近", ["D180", "JL"], "DAY",
     "{S} 50mm 45度斜角膝上中近景，背景柔和浅景深延续<image1>晴空仙宗石柱、飘动长幡与远方青绿仙峰。"
     "画面唯一少女（严格采用<image2>玄黑暗朱砂短装与高马尾暗红丝带）双手刚轻拍完衣袖浮灰，昂起精致小巧下巴望向左上方高台，歪头带着毫不畏惧的俏皮反骨挑衅笑意，日光洒在发丝与肩头。"),
    ("S11", "手按玉栏_破防+500系统弹出", ["D0", "SQH", "SYSB"], "DAY",
     "{S} 85mm浅景深紧绷戏剧近景，背景柔和虚化延续<image1>晴空仙宗殿宇与汉白玉雕花栏杆。"
     "银发束青玉莲冠的冷峻剑尊（严格采用<image2>）保持站姿，冷白修长的左手五指紧扣按在身侧完整无损的汉白玉雕花栏杆柱头上（起势态：栏杆此刻尚完好无裂纹！），"
     "他冰蓝凤眸骤然寒光乍现、下颌微紧压抑着三百年罕见的怒意；"
     "画面右上方靠近他头侧半空以3D斜透视悬浮着一块半透明玄黑鎏金全息系统面板（严格延续<image3>边框风格），"
     "面板内清晰发光显示两行中文：「【天道破防系统】」和「仙尊破防 +500 · 炼气三层！」（绝不出现99999或筑基字样），微光映亮他紧绷侧脸。"),
    ("S12", "足底金纹_气浪爆发前起势", ["D90", "JL", "SWE"], "DAY",
     "{S} 35mm人眼平视双人中全景（1:1真实踩地尺度），背景延续<image1>明媚晴空下的仙宗大殿侧廊与汉白玉广场。"
     "画面左侧，玄黑暗朱砂短装过膝靴少女（严格采用<image2>）傲然踩地而立，脚下汉白玉石板刚亮起一圈蓄势待发的炽烈淡古鎏金灵气光纹（起势态：冲击波尚未轰然炸开）；"
     "画面右侧两米外，烟藕粉仙裙师姐（严格采用<image3>）正惊愕转头看向她，白纱轻袖刚被微风掀起。"),
    ("S13", "弟子哗然_群像震惊", ["D180"], "DAY",
     "{S} 50mm人眼平视中景群像（真实人体尺度），严格延续<image1>晴空仙宗广场两侧雕龙石柱与远山。"
     "二十余名月白道袍太清外门弟子衣袍与发丝被刚掠过的一阵灵气余波拂动，前中排弟子人人脸色剧变、仰头瞪大双眼面露不可置信的震惊哗然之色。"),
]

SHOTS += [
    # ===== 第三幕：仙尊动怒天色骤暗 -> 气哭暴击 -> 天劫降临（同建筑暗黑劫云 · STORM） =====
    ("S14", "三寒起势_天色骤暗仙尊动怒", ["R0", "SQH"], "STORM",
     "{S} 35mm低角度微仰英雄中全景（1:1真实尺度），场景瞬间切入同建筑乌云压顶的<image1>暗黑太清主殿、燃火青铜火盆与狂风长幡（天空因仙尊盛怒骤暗！）。"
     "画面中央，银发束青玉莲冠的霜白长袍剑尊（严格采用<image2>）银发与衣袂狂舞，身后一柄晶莹冰蓝霜华剑正亮起刺目冰蓝寒芒、左右刚幻化出两道半透明冰剑虚影（起势态：三剑尚未完全成形出击），冷冽威压窒息。"),
    ("S15", "寒压死撑_俯拍濒死谷底", ["R180", "JL"], "STORM",
     "{S} 35mm高角度强压迫感俯拍中景，背景延续<image1>暗黑劫云下的汉白玉广场地面与火盆。"
     "玄黑暗朱砂短装过膝靴少女（严格采用<image2>）双足死死钉在尚完好的白玉石板上，双膝受无形巨压微弯硬撑不跪，双肩紧绷、额角渗出冷汗，嘴角刚沁出一缕细小殷红血丝，抬头眼神倔强不屈。"),
    ("S16", "女配阴笑_85mm暗调近景", ["R0", "SWE"], "STORM",
     "{S} 85mm f/1.4浅景深侧面胸上近景，背景强烈虚化为<image1>暗黑劫云与暖橙火盆光斑。"
     "烟藕粉月白莲花仙裙师姐（严格采用<image2>珍珠粉莲发钗与白纱轻袖）抱臂侧立，微垂眼眸望向画外左侧，娇美脸庞勾起一抹残忍幸灾乐祸的冷笑。"),
    ("S17", "抹血叫板_低机位英雄仰拍", ["R180", "JL"], "STORM",
     "{S} 50mm极低机位英雄仰拍膝上中近景，背景柔和虚化延续<image1>乌云狂风翻涌的墨青仙山与烈火青铜盆。"
     "玄黑暗朱砂短装少女（严格采用<image2>）双膝半弯刚要强撑挺直，白皙右手大拇指正轻按在嘴角血迹旁准备狠狠抹去，高马尾与暗红丝带狂舞，琥珀眼眸燃起野性反骨痞笑，蓄势向前跨步。"),
    ("S18", "气哭名场面_破防99999系统暴击", ["R0", "SQH", "SYSF"], "STORM",
     "{S} 85mm f/1.4极致胸上正脸大特写，背景完全强烈虚化为<image1>暗青劫云与暖金火光光斑。"
     "绝美清冷的银发束青玉莲冠剑尊（严格采用<image2>完美BJD建模脸与霜白淡金领口），"
     "他三百年波澜不惊的冷白俊脸上，狭长冰蓝灰凤眸的眼尾与下眼睑赫然泛起一抹极致克制的耻辱绯红，眼眶中蓄满清澈欲落未落的隐忍水光（严禁画出粗硬假泪条），薄唇紧抿，破碎感与羞怒美学封神；"
     "画面右侧前景以强烈3D斜角大透视悬浮着一块炽烈赤金雷纹全息系统光幕（严格延续<image3>的国风玉简边框、红金进度条与文字排版），"
     "清晰发着金红强光显示中文「【天道破防系统】」「道心破防 +99999 · 筑基天劫降临！」，炽烈金红光芒强烈映照在他泛红蓄泪的眼尾与冷白侧颊上。"),
    ("S19", "劫云凝雷_40度大斜角仰拍", ["R90", "SWE"], "STORM",
     "{S} 35mm 40度大斜角极端仰拍大场面，场景延续<image1>暗黑太清殿侧廊、高耸雕龙石柱与墨黑暴风天空。"
     "漆黑翻涌的巨型劫云漩涡中央，一道耀眼紫金色天劫神雷刚在云眼凝聚成形撕裂暗空（起势态：雷柱尚未落地）；"
     "画面右下角中前景，烟藕粉仙裙师姐（严格采用<image2>）花容失色猛然仰头望天、张口惊恐欲喊。"),

    # ===== 第三幕尾声反应镜 + 第四幕绝杀反转（劫云散去重归明媚晴空 · DAY，仙尊无玉冠披散银发！） =====
    ("S22", "女配掉帕_众弟子石化反应", ["D180", "SWE"], "DAY",
     "{S} 50mm人眼平视中景（1:1真实人体尺度），劫云散去重归<image1>明媚晴空下的汉白玉广场与两侧站列的月白道袍弟子。"
     "画面中前景烟藕粉仙裙师姐（严格采用<image2>）面色煞白呆立原地，右手纤指刚惊骇松开，一方洁白丝帕正从她指尖刚脱手悬在半空；后景两侧站列的白衣弟子集体瞠目结舌彻底石化。"),
    ("S23", "银发散落_破境光环前特写", ["D0", "SQH"], "DAY",
     "{S} 85mm f/1.4浅景深胸上近景微仰特写，背景强烈虚化延续<image1>劫云散尽后的明媚晴空与仙宗飞檐光斑。"
     "霜白长袍剑尊（严格采用<image2>面容与服饰）**头顶青玉莲冠已碎裂完全不见，一头如瀑银白长发彻底散落凌乱披肩**，几缕银丝垂过依然微红的眼尾；"
     "他正低头凝视自己胸前微微发颤的冷白剑手，胸口衣襟处刚泛起一缕清冽微弱的冰蓝剑意微光（起势态：光环尚未全面荡开），神情罕见失神震撼。"),
    ("S24", "背手行礼_晴空轻快走近中景", ["D90", "JL"], "DAY",
     "{S} 50mm人眼平视中景（1:1真实踩地尺度），背景延续<image1>重归明媚晴空日光、青绿远山与微有裂痕的汉白玉广场。"
     "玄黑暗朱砂短装过膝长靴少女（严格采用<image2>）周身萦绕一圈极轻盈克制的淡古鎏金筑基灵光，双手背在身后轻快踩过白玉石板走向画面左侧，脸上挂着得意狡黠的胜利微笑。"),
    ("S25", "拭泪冷笑_披发仙尊压迫近景", ["D0", "SQH"], "DAY",
     "{S} 85mm f/1.4浅景深正面胸上近景，背景柔和虚化延续<image1>晴空仙宗殿宇与暖金晨光。"
     "霜白长袍剑尊（严格采用<image2>面容与服饰，**无青玉莲冠、满头银白长发散落披肩**）缓缓抬起修长冷白手指，指尖轻触微红眼尾旁欲拭去水光，"
     "冰蓝凤眸沉沉锁死镜头方向，三百年冷峻薄唇破天荒勾起一抹极其危险又克制的腹黑冷笑。"),
    ("S26", "寒剑垂侧_双人侧面扣人起势", ["D90", "SQH", "JL"], "DAY",
     "{S} 35mm人眼平视双人侧面中景（1:1真实身高与踩地比例），背景延续<image1>明媚晴空仙宗侧廊与青绿远山。"
     "画面左侧，**满头银发散落披肩、无青玉莲冠**的霜白长袍剑尊（严格采用<image2>）冷傲而立，一柄重新凝聚的晶莹冰蓝霜华剑正握在他垂于身侧的右手中（起势态：剑身尚未抬起指人）；"
     "画面右侧三步外，玄黑暗朱砂短装过膝靴少女（严格采用<image3>）正得意抱臂微微歪头看着他。"),
    ("S28", "披发吐字_腹黑冷笑定格", ["D0", "SQH"], "DAY",
     "{S} 85mm f/1.4极具电影张力的正面大特写，背景完全奶油虚化延续<image1>明媚晴空暖金天光与仙宗光斑。"
     "霜白长袍剑尊（严格采用<image2>完美BJD建模脸，**无玉冠、如瀑银白长发随晴空晨风轻扬散落肩侧**），冰蓝凤眸微眯带着势在必得的腹黑笑意直视镜头，薄唇微启，晨光勾勒封神颜值。"),
]


def build_workflow(mode: str, refs: list[str], prompt: str, width: int, height: int, res_budget: int, seed: int, prefix: str) -> dict:
    unet = "qwen_image_2.1_turbo_int8_convrot.safetensors" if mode == "turbo" else "qwen_image_2.1_int8_convrot.safetensors"
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": unet, "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_8b_int8_convrot.safetensors", "type": "qwen_image", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_2.1_vae_bf16.safetensors"}},
        "4": {"class_type": "QwenImage21Cache", "inputs": {"model": ["1", 0], "device": "auto", "dtype": "default"}},
        "6": {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
    }
    enc_inputs = {"clip": ["2", 0], "vae": ["3", 0], "prompt": prompt, "negative_prompt": "", "resolution": res_budget}
    for i, key in enumerate(refs, start=1):
        nid = str(20 + i)
        wf[nid] = {"class_type": "LoadImage", "inputs": {"image": ASSETS[key]}}
        enc_inputs[f"images.image_{i}"] = [nid, 0]
    wf["5"] = {"class_type": "TextEncodeQwenImage21", "inputs": enc_inputs}
    if mode == "turbo":
        wf["7"] = {"class_type": "ManualSigmas", "inputs": {"sigmas": TURBO_SIGMAS}}
        wf["8"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}}
        wf["9"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}}
        wf["10"] = {"class_type": "CFGGuider", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["5", 1], "cfg": 1.0}}
        wf["11"] = {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["9", 0], "guider": ["10", 0], "sampler": ["8", 0], "sigmas": ["7", 0], "latent_image": ["6", 0]}}
    else:
        wf["11"] = {"class_type": "KSampler", "inputs": {
            "model": ["4", 0], "positive": ["5", 0], "negative": ["5", 1], "latent_image": ["6", 0],
            "seed": seed, "steps": 25, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0,
        }}
    wf["12"] = {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["3", 0]}}
    wf["13"] = {"class_type": "SaveImage", "inputs": {"images": ["12", 0], "filename_prefix": prefix}}
    return wf


def submit_and_wait(api: str, wf: dict, timeout_s: int = 360) -> list[str]:
    req = urllib.request.Request(f"{api}/prompt", data=json.dumps({"prompt": wf}).encode("utf-8"), headers={"Content-Type": "application/json"})
    pid = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))["prompt_id"]
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        h = json.loads(urllib.request.urlopen(f"{api}/history/{pid}", timeout=15).read().decode("utf-8"))
        if pid in h:
            item = h[pid]
            if item.get("status", {}).get("status_str") == "error":
                raise RuntimeError(f"ComfyUI error: {json.dumps(item.get('status'), ensure_ascii=False)[:800]}")
            return [im["filename"] for out in item.get("outputs", {}).values() for im in out.get("images", [])]
        time.sleep(1.5)
    raise TimeoutError(f"Prompt {pid} timed out after {timeout_s}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default=API)
    ap.add_argument("--mode", choices=["turbo", "std"], default="turbo")
    ap.add_argument("--shots", default="all")
    ap.add_argument("--count", type=int, default=2)
    ap.add_argument("--width", type=int, default=1088)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--res-budget", type=int, default=1024)
    args = ap.parse_args()

    wanted = None if args.shots.lower() == "all" else {s.strip().upper() for s in args.shots.split(",") if s.strip()}
    selected = [s for s in SHOTS if wanted is None or s[0] in wanted]
    print(f"=== 《反骨小师妹》EP.01 Wave1 v2 (DAY+STORM) | {len(selected)} shots x {args.count} = {len(selected)*args.count} imgs ===", flush=True)
    for sid, label, refs, weather, tmpl in selected:
        style = DAY_S if weather == "DAY" else STORM_S
        prompt = tmpl.format(S=style)
        for k in range(1, args.count + 1):
            seed = random.randint(1, 2**48 - 1)
            prefix = f"p02_wave1_v2/{sid}_{label}_v{k}"
            t0 = time.time()
            imgs = submit_and_wait(args.api, build_workflow(args.mode, refs, prompt, args.width, args.height, args.res_budget, seed, prefix))
            print(f"  [OK] {sid}_{label} #{k} ({weather}, seed={seed}) -> {imgs} in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
