#!/usr/bin/env python3
"""
《反骨小师妹》EP.01 Qwen-Image 2.1 云端 ComfyUI 批量首帧脚本（红果 v2.0 唯美莫兰迪版）
支持：
  1) --stage env   : 若未在即梦出 v2 场景空镜，先用云端 Qwen-Image 2.1 顺序生成 ENV_0 -> ENV_180 / ENV_90
  2) --stage wave1 : 第 1 波 25 镜独立并行起势首帧（S01–S19, S22–S26, S28）
用法：
  python cloud_batch_qwen21_ep01.py --stage wave1 --mode turbo --shots all --count 1
  python cloud_batch_qwen21_ep01.py --stage wave1 --mode std --shots S03,S18,S23 --count 2
"""
import argparse, json, random, time, urllib.request
from pathlib import Path

API = "http://127.0.0.1:6006"
TURBO_SIGMAS = "1.0, 0.978453, 0.95418, 0.926626, 0.89508, 0.845148, 0.704534, 0.414568, 0"

# 云端 /root/ComfyUI/input/ 下的文件名映射（场景空镜始终放 <image1> 锁死 9:16 与方位角！）
ASSETS = {
    "E0":  "ENV_0_问心台_0度正向.png",
    "E180":"ENV_180_问心台_180度反向云海弟子.png",
    "E90": "ENV_90_问心台_90度侧斜倒地香炉.png",
    "JL":  "CHAR_JL_姜离_四视图.png",
    "SQH": "CHAR_SQH_沈清寒_四视图.png",
    "SWE": "CHAR_SWE_苏婉儿_四视图.png",
    "SYS": "ASSET_SYS_UI_天道破防系统.jpg",
}

STYLE = (
    "顶级唯美2.5D国风半厚涂与现代工笔细描融合的红果精品漫剧9:16竖屏电影静帧，"
    "细腻3D立体光影、哑光奶油瓷肌、低饱和高级莫兰迪冷青灰白玉与克制古鎏金色调，"
    "9.5头身精致BJD东方建模脸，柔和数字笔触与丝绸玉石材质清晰，清透无塑料油光，无水印。"
)

# 每个分镜：第一个参考图必为对应方位场景底图(<image1>)，严格禁止全集共用 ENV_0！
# 动作镜严格只画「动作前 0.1s 起势蓄力态」，严禁高潮定格海报！
SHOTS = [
    # ===== 第一幕：黄金开场钩子 =====
    ("S01", "冰剑悬鼻_90度全景起势", ["E90", "JL", "SQH"],
     "{S} 90度侧斜大纵深中远景，场景建筑、汉白玉广场与地面倒地冒青烟的古青铜香炉及散落黑香灰严格延续<image1>。"
     "画面左侧白玉高台阶梯前，霜白长袍银发束青玉莲冠的清冷剑尊（严格采用<image3>外貌与服饰）负手冷立，雪白袍角沾着一抹刺眼黑灰；"
     "画面中右侧，玄黑暗朱砂短装过膝长靴的少女（严格采用<image2>外貌、高马尾古铜发簪与服饰）挺直脊背立于香炉旁；"
     "一柄晶莹剔透的冰蓝色灵剑「霜华剑」悬停在她鼻尖前30厘米处泛着冷冽寒雾。严格仅有一位女主与一位仙尊，绝无分身。"),
    ("S02", "沾灰袍角_仰拍宣判", ["E0", "SQH"],
     "{S} 低机位微仰中景，背景严格延续<image1>玄黑玉座、鎏金屏风与汉白玉栏杆。"
     "画面中央仅有一位男性角色：清冷孤傲的银发剑尊（严格采用<image2>外貌、青白玉莲冠、冰蓝灰凤眸与霜白淡金云纹长袍）"
     "威严立于白玉栏杆前，雪白袍角下摆处沾染一团明显黑灰，他右手微抬优雅控剑，冷若冰霜俯视镜头方向，银发随山风轻扬。"),
    ("S03", "移焦亮金瞳_系统绑定光幕", ["E180", "JL", "SYS"],
     "{S} 180度异背景反打胸上近景，背景严格延续<image1>翻涌青烟云海与远景跪列白衣弟子。"
     "画面右侧极近前景有一截浅景深虚化的晶莹冰蓝色剑锋斜入画；"
     "焦点锐利锁死在中左景唯一女性角色（严格采用<image2>外貌、高马尾暗红丝带、古铜碧玉发簪与玄黑暗朱砂交领劲装），"
     "她正从低垂眼睫缓缓抬眸，琥珀茶金狐狸眼底亮起一抹灵动璀璨金芒，唇角似笑非笑；"
     "画面左上方半空以强烈3D斜透视悬浮着一块半透明玄黑鎏金玉简全息系统光幕（严格延续<image3>的鎏金边框与国风系统UI样式），"
     "光幕上清晰发着暖金光显示中文「【天道破防系统】」「已绑定 · 激怒大佬返现修为！」，暖金色全息光晕柔和映照在姜离的侧脸与发丝上。"),
    ("S04", "偏头毒舌_荷式歪斜近景", ["E180", "JL"],
     "{S} 10度荷式微斜近景，背景严格延续<image1>云海与远景白衣弟子。"
     "画面严格只有唯一女性角色（严格采用<image2>外貌、高马尾古铜发簪与玄黑暗朱砂短打劲装），"
     "一柄冰蓝剑锋虚化停在画面边缘右侧，她双臂自然垂侧不碰剑锋，刻意微微侧偏小脸避开锋芒，挑起一侧细眉，琥珀眼眸狡黠上下打量画外仙尊，唇角勾起俏皮反骨歪笑。"),

    # ===== 第二幕：委屈积攒 + 物证打脸 + 初次破防 =====
    ("S05", "绿茶告状_侧面双人起势", ["E90", "SWE", "SQH"],
     "{S} 90度侧面中景，背景延续<image1>汉白玉高台与倒地香炉。"
     "左侧白玉栏杆前立着冷峻银发白袍剑尊（严格采用<image3>外貌与霜白仙袍，袍角沾黑灰）；"
     "其右前侧一名烟藕粉月白莲花仙裙女子（严格采用<image2>外貌、珍珠粉莲发钗与白纱轻袖）手攥洁白丝帕、身体微前倾准备上前轻拂仙尊袍角，面上作楚楚可怜状，余光却暗藏心机斜瞥画面右侧。"),
    ("S06", "台下群嘲_俯拍弟子生态", ["E180"],
     "{S} 高机位俯拍中远景，严格延续<image1>太清问心台白玉长阶与青烟云海。"
     "长阶上二十余名身穿统一月白道袍的年轻太清外门弟子正纷纷抬头望向高台方向，交头接耳面露轻蔑嗤笑，其中两三名弟子抬手朝高台方向指指点点，气氛喧哗压迫。"),
    ("S07", "粉鞋沾灰_极低贴地物证", ["E180", "SWE"],
     "{S} 极低贴地微距特写，严禁出现任何人脸或上半身！严格裁切于脚踝以下局部："
     "光滑温润的汉白玉石板地面上，一截烟藕粉月白莲花暗绣长裙下摆（参考<image2>）下方，完整露出一只精致的淡烟粉色绣花真丝高跟绣鞋，"
     "粉嫩洁净的鞋尖表面赫然刺眼地沾着一撮乌黑散落的香灰颗粒，对比极强，景深极浅。"),
    ("S08", "抱胸指鞋_180度反打中近景", ["E180", "JL"],
     "{S} 180度异背景反打中近景，背景严格延续<image1>青烟云海与远景阶梯。"
     "画面唯一女性角色（严格采用<image2>外貌、高马尾古铜发簪与玄黑暗朱砂短装）双臂抱胸，重心慵懒后靠，左手抱臂、右手正蓄势抬起准备指向画外下方，琥珀美眸满含戏谑讽刺，唇角轻扬。"),
    ("S09", "绿茶僵笑_正面微表情特写", ["E0", "SWE"],
     "{S} 胸上正脸特写，背景严格延续<image1>玄黑雕龙石柱与白玉高台。"
     "画面严格只有唯一女性角色（严格采用<image2>外貌、珍珠粉玉莲花发钗与烟藕粉白纱莲花仙裙），"
     "她脸上还残留半秒前装出来的温柔浅笑，但双眸骤然微缩泛起一丝被当场戳穿的惊慌与僵硬，哑光瓷肌质感细腻。"),
    ("S10", "拍灰毒舌_45度斜角逼近", ["E180", "JL"],
     "{S} 45度斜角中景，背景严格延续<image1>翻涌云海与玄黑龙柱。"
     "画面唯一女性角色（严格采用<image2>外貌、玄黑暗朱砂短装与过膝黑金长靴）刚拍完袖口浮灰，昂起精致小巧下巴望向左上方高台，歪头带着毫不畏惧的反骨挑衅笑意，马尾暗红丝带随风轻扬。"),
    ("S11", "手按玉栏_破防+500系统弹出", ["E0", "SQH", "SYS"],
     "{S} 紧绷戏剧张力近景，背景严格延续<image1>玄黑屏风与汉白玉栏杆。"
     "银发束青玉莲冠的冷峻剑尊（严格采用<image2>外貌与霜白仙袍）保持站姿，冷白修长的左手五指紧扣按在身侧完整无损的汉白玉雕花栏杆柱头上（起势态：栏杆此刻尚完好无裂纹！），"
     "他冰蓝凤眸骤然寒光暴涨、下颌微紧、眉宇间压抑着三百年来罕见的怒意；"
     "画面右上方靠近他头侧半空以3D斜透视骤然悬浮出一块半透明玄黑鎏金全息系统光幕（严格延续<image3>的国风系统面板样式），"
     "光幕发着炽热赤金微光清晰显示中文「【天道破防系统】」「仙尊破防 +500 · 炼气三层！」，暖金红全息光反照在他冰冷紧绷的侧脸上。"),
    ("S12", "足底金纹_气浪爆发前起势", ["E90", "JL", "SWE"],
     "{S} 90度侧斜中景，背景严格延续<image1>汉白玉广场与云海。"
     "画面左侧，玄黑暗朱砂短装过膝靴少女（严格采用<image2>）傲然而立，脚下汉白玉石板刚亮起一圈蓄势待发的炽烈淡古鎏金灵气光纹（起势态：冲击波尚未轰然炸开）；"
     "画面右侧两米外，烟藕粉仙裙师姐（严格采用<image3>）正惊愕转头看向她，白纱轻袖微动。"),
]

SHOTS += [
    # ===== 第三幕：濒死谷底 -> 气哭名场面 -> 天劫反杀 + 双重反应镜 =====
    ("S13", "弟子哗然_群像震惊", ["E180"],
     "{S} 中远景俯拍群像，严格延续<image1>白玉长阶与云海。"
     "二十余名月白道袍太清外门弟子衣袍被一阵刚掠过的灵气余波轻轻拂动，人人脸色剧变、仰头瞪大双眼面露不可置信的震惊哗然之色。"),
    ("S14", "三寒起势_仙尊动怒广角", ["E0", "SQH"],
     "{S} 低角度大广角仰拍，背景严格延续<image1>暗云压顶的玄黑屏风高台。"
     "银发束青玉莲冠的霜白长袍剑尊（严格采用<image2>）银发与衣袂狂舞，天色骤暗，身后一柄晶莹冰蓝霜华剑正亮起刺目冰蓝寒芒、左右刚幻化出两道半透明冰剑虚影（起势态：三剑尚未完全成形出击），压迫感窒息。"),
    ("S15", "寒压死撑_俯拍濒死谷底", ["E180", "JL"],
     "{S} 高角度强压迫感俯拍主观视角，背景为汉白玉广场地面与云海边缘（参考<image1>）。"
     "玄黑暗朱砂短装过膝靴少女（严格采用<image2>）双足死死钉在尚完好的白玉石板上，双膝受无形巨压微弯硬撑不跪，双肩紧绷、额角渗出冷汗，嘴角刚沁出一缕细小殷红血丝，抬头眼神倔强不屈。"),
    ("S16", "女配阴笑_侧面近景", ["E0", "SWE"],
     "{S} 侧面胸上近景，背景严格延续<image1>玄黑雕龙石柱。"
     "烟藕粉月白莲花仙裙师姐（严格采用<image2>外貌、珍珠粉莲发钗与白纱轻袖）退至石柱旁抱臂站定，微垂眼眸望向画外左侧，娇美脸庞勾起一抹残忍幸灾乐祸的冷笑。"),
    ("S17", "抹血叫板_低机位英雄仰拍", ["E180", "JL"],
     "{S} 极低机位英雄仰拍中景，背景为乌云翻涌的云海（延续<image1>）。"
     "玄黑暗朱砂短装过膝长靴少女（严格采用<image2>）双膝微弯刚要挺直，白皙右手大拇指正轻按在嘴角那缕血迹旁准备狠狠抹去，马尾与暗红丝带狂舞，琥珀眼眸燃起野性反骨痞笑，蓄势向前跨步。"),
    ("S18", "气哭名场面_破防99999系统暴击", ["E0", "SQH", "SYS"],
     "{S} 极致胸上正脸大特写，背景虚化延续<image1>暗云鎏金高台。"
     "绝美清冷的银发束青玉莲冠剑尊（严格采用<image2>完美BJD建模脸与霜白淡金领口），"
     "他三百年波澜不惊的冷白俊脸上，狭长冰蓝灰凤眸的眼尾与下眼睑赫然泛起一抹极致克制的耻辱绯红，眼眶中蓄满清澈欲落未落的隐忍水光（严禁画出粗硬假泪条），薄唇紧抿，破碎感与羞怒美学封神；"
     "画面右侧前景以强烈3D斜角大透视悬浮着一块炽烈赤金雷纹全息系统光幕（严格延续<image3>的国风玉简边框与红金进度条），"
     "清晰发着金红强光显示中文「【天道破防系统】」「道心破防 +99999 · 筑基天劫降临！」，金红全息光芒强烈映照在他泛红蓄泪的眼尾与冷白侧颊上。"),
    ("S19", "劫云凝雷_40度大斜角仰拍", ["E90", "SWE"],
     "{S} 40度大斜角极端仰拍大场面，场景延续<image1>太清问心台高耸龙柱与墨黑天空。"
     "漆黑翻涌的巨型劫云漩涡中央，一道耀眼紫金色天劫神雷刚在云眼凝聚成形撕裂暗空（起势态：雷柱尚未落地）；"
     "画面右下角前景，烟藕粉仙裙师姐（严格采用<image2>）花容失色猛然仰头望天、张口欲喊惊恐万分。"),
    # S20, S21 为第 2 波尾帧接力（接 S19 / S20 视频真实尾帧），不在此波并行生成！
    ("S22", "女配掉帕_众弟子石化反应", ["E180", "SWE"],
     "{S} 180度反打中景，背景严格延续<image1>弥漫微尘的白玉广场与阶梯上二十余名白衣弟子。"
     "画面中前景烟藕粉仙裙师姐（严格采用<image2>）面色煞白呆立原地，右手纤指刚惊骇松开，一方洁白丝帕正从她指尖刚脱手悬在半空；后景台下众白衣弟子集体瞠目结舌彻底石化。"),
    ("S23", "银发散落_破境光环前特写", ["E0", "SQH"],
     "{S} 胸上近景微仰特写，背景延续<image1>烟尘微散的暗金问心台。"
     "剑尊（严格采用<image2>面容与霜白仙袍）**头顶青玉莲冠已碎裂不见，一头如瀑银白长发彻底散落凌乱披肩**，几缕银丝垂过依然微红的眼尾；"
     "他正低头凝视自己胸前微微发颤的冷白剑手，胸口衣襟处刚泛起一缕微弱清冽的冰蓝剑意微光（起势态：光环尚未全面荡开），神情罕见失神震撼。"),

    # ===== 第四幕：绝杀反转 + 强扣寝殿爆笑钩子 =====
    ("S24", "背手行礼_轻快走近中景", ["E90", "JL"],
     "{S} 低机位中景，背景严格延续<image1>烟尘渐散、石板微裂的汉白玉问心台与云海。"
     "玄黑暗朱砂短装过膝长靴少女（严格采用<image2>）周身萦绕一圈极柔和克制的淡古鎏金筑基灵光，双手背在身后轻快踩过碎砖走向画面左侧，脸上挂着得意狡黠的胜利微笑。"),
    ("S25", "拭泪冷笑_披发仙尊压迫近景", ["E0", "SQH"],
     "{S} 正面胸上近景，背景严格延续<image1>玄黑屏风高台。"
     "霜白长袍剑尊（严格采用<image2>面容与服饰，**无青玉莲冠、满头银白长发散落披肩**）缓缓抬起修长冷白手指，指尖轻触微红眼尾旁欲拭去水光，"
     "冰蓝凤眸沉沉锁死镜头方向，三百年冷峻薄唇破天荒勾起一抹极其危险又克制的腹黑冷笑。"),
    ("S26", "寒剑垂侧_双人侧面扣人起势", ["E90", "SQH", "JL"],
     "{S} 90度双人侧面中景，背景严格延续<image1>烟尘散尽的问心台与远方云海。"
     "画面左侧，**满头银发散落无玉冠**的霜白长袍剑尊（严格采用<image2>）冷傲而立，一柄重新凝聚的晶莹冰蓝霜华剑正握在他垂于身侧的右手中（起势态：剑身尚未抬起指人）；"
     "画面右侧三步外，玄黑暗朱砂短装少女（严格采用<image3>）正得意抱臂微微歪头看着他。"),
    # S27 为第 2 波尾帧接力（承接 S26 剑指眉心尾帧切 180° 姜离炸毛爆笑特写）！
    ("S28", "披发吐字_腹黑冷笑定格", ["E0", "SQH"],
     "{S} 极具电影张力的正面大特写，背景深邃虚化延续<image1>暗金高台。"
     "霜白长袍剑尊（严格采用<image2>完美BJD建模脸，**无玉冠、如瀑银白长发随风轻扬散落肩侧**），冰蓝凤眸微眯带着势在必得的腹黑笑意直视镜头，薄唇微启，冷暖轮廓光勾勒封神颜值。"),
]

ENV_PROMPTS = [
    ("ENV_0", [],
     "顶级唯美2.5D国风半厚涂与细腻3D电影立体光影融合的仙侠建筑空间空镜概念图，9:16竖屏构图，完全空无一人（严禁出现任何人物或剪影）。"
     "低饱和高级莫兰迪青烟灰、温润汉白玉、深玄曜石黑与克制做旧古鎏金色调，绝无廉价页游炫光。"
     "云海之巅的宏伟汉白玉露天问心台广场，正面向北（0度）微仰纵深拍摄：抛光微反光的汉白玉长桥与雕花白玉栏杆阶梯向上延伸，"
     "高台尽头为极具雕塑感的玄黑曜石仙尊主座与高耸暗玄黑曜石鎏金太清古篆屏风；两侧矗立哑光玄黑雕龙石柱与青铜香鼎；"
     "远方低饱和烟青云海与清冷远山，头顶层叠墨青乌云透下几束克制暖金丁达尔天光，冷青与暖金高级冷暖对冲，无水印。"),
    ("ENV_180", ["E0"],
     "仅参考输入图<image1>的顶级唯美2.5D国风半厚涂与细腻3D立体光影画风、低饱和高级莫兰迪青烟灰白玉色调、汉白玉石板栏杆与玄黑雕龙石柱材质，"
     "将机位完整旋转180度（反向朝南俯瞰拍摄），9:16竖屏构图：站在太清问心台高台边缘背对仙尊宝座向外俯瞰，"
     "宽阔汉白玉广场与白玉雕花阶梯向下延伸至漫无边际的低饱和青烟云海与远方淡墨仙峰；两侧立着同款玄黑雕龙石柱与青铜香鼎；"
     "下方宽阔白玉长阶上整整齐齐跪列着二十余名微微虚化的月白道袍外门弟子背影（画面前景空置绝无主角，专用于180度异背景反打），无水印。"),
    ("ENV_90", ["E0"],
     "仅参考输入图<image1>的顶级唯美2.5D国风半厚涂与细腻3D立体光影画风、低饱和高级莫兰迪色调与建筑材质，完全空无一人（严禁出现任何人物或剪影），9:16竖屏构图。"
     "机位切换至太清问心台90度侧斜大纵深视角：画面左侧可见白玉阶梯上方的玄黑曜石仙尊主座与鎏金古篆屏风侧面，"
     "画面右侧为开阔低饱和青烟云海、远山与同款玄黑雕龙石柱；画面中前景温润光滑的汉白玉石板地面上，"
     "赫然倒着一只精致做旧古青铜手提小香炉，炉口袅袅升起一缕细轻青烟，白玉地面洒开一滩刺眼的灰黑色香灰与几根断香。无水印。"),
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
    ap.add_argument("--stage", choices=["env", "wave1"], default="wave1")
    ap.add_argument("--mode", choices=["turbo", "std"], default="turbo")
    ap.add_argument("--shots", default="all", help="Comma-separated shot IDs or 'all'")
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--width", type=int, default=1088)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--res-budget", type=int, default=1024)
    args = ap.parse_args()

    if args.stage == "env":
        out_root = Path("/root/ComfyUI/output")
        in_root = Path("/root/ComfyUI/input")
        for eid, refs, prompt in ENV_PROMPTS:
            seed = random.randint(1, 2**48 - 1)
            prefix = f"p02_env/{eid}"
            t0 = time.time()
            imgs = submit_and_wait(args.api, build_workflow(args.mode, refs, prompt, args.width, args.height, args.res_budget, seed, prefix))
            print(f"[ENV OK] {eid} -> {imgs} in {time.time()-t0:.1f}s", flush=True)
            if imgs and in_root.exists():
                src = out_root / imgs[0]
                if not src.exists():
                    matches = list(out_root.rglob(imgs[0]))
                    src = matches[0] if matches else src
                if src.exists():
                    target = in_root / ASSETS["E0" if eid == "ENV_0" else ("E180" if eid == "ENV_180" else "E90")]
                    target.write_bytes(src.read_bytes())
                    print(f"  synced -> {target}", flush=True)
        return

    wanted = None if args.shots.lower() == "all" else {s.strip().upper() for s in args.shots.split(",") if s.strip()}
    selected = [s for s in SHOTS if wanted is None or s[0] in wanted]
    print(f"=== 《反骨小师妹》EP.01 Wave1 | mode={args.mode} | {len(selected)} shots x {args.count} | {args.width}x{args.height} ===", flush=True)
    for sid, label, refs, tmpl in selected:
        prompt = tmpl.format(S=STYLE)
        for k in range(1, args.count + 1):
            seed = random.randint(1, 2**48 - 1)
            prefix = f"p02_ep01_kf/{args.mode}/{sid}_{label}_v{k}"
            t0 = time.time()
            imgs = submit_and_wait(args.api, build_workflow(args.mode, refs, prompt, args.width, args.height, args.res_budget, seed, prefix))
            print(f"  [OK] {sid}_{label} #{k} ({args.mode}, seed={seed}) -> {imgs} in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
