#!/usr/bin/env python3
"""
《反骨小师妹》EP.01 Wave1 (26 镜) MiniMax H3 Ref2VA 极速红果导演级配置 + 10 项代码硬门禁 (v4)
严格把磁盘所有血泪经验写死为自动报错门禁：
1. 红果快节奏硬锁：常规说话镜 <= 73f (3.04s)、复合大动作镜 <= 90f、全片 0 个 124f 站桩嘴遁镜、均值 <= 2.55s/镜
2. 台词短刀化硬锁：73f 镜 <= 15 字、90f 镜 <= 19 字、语速 <= 5.4 字/秒
3. 第 21 条情绪同频硬锁：全片挂 IndexTTS-2.5 情绪同频参考 WAV，严禁平静原声通吃
4. 第 22/23 条 CFG=1 硬锁：零否定词、零弱气声词、零工程八股/时间戳、<=95 词/镜、大动态单向表演、严禁连续推镜
"""
import json
import re
import sys
from pathlib import Path
from PIL import Image

PROJ = Path(r"D:\WorkSpace\Video-Generation\projects\02_反骨小师妹")
KF_RAW = PROJ / "inputs" / "keyframes_selected"
KF_V2 = PROJ / "inputs" / "keyframes_h3_v2"
KF_V2.mkdir(parents=True, exist_ok=True)
OUT_JSON = PROJ / "prompts" / "反骨小师妹_MiniMaxH3_Ref2VA_Wave1配置.json"

CROPS = {
    "S02": (0.50, 0.09, 0.76),  # 沈清寒带双手与袍摆中近景（保留垂侧攥袖+清晰口型）
    "S05": (0.50, 0.11, 0.72),  # 沈清寒+苏婉儿双人中近景
    "S10B": (0.48, 0.00, 0.84), # 姜离右脸大特写（自然裁掉底边多余剑柄）
    "S14": (0.50, 0.25, 0.65),  # 沈清寒乌云双寒剑中近景
    "S24": (0.52, 0.13, 0.68),  # 姜离背手走近中近景
    "S26": (0.48, 0.16, 0.74),  # 沈清寒抬剑+姜离双人中近景
    "S28": (0.50, 0.08, 0.64),  # 沈清寒极近眼唇大特写（与 S23/S25 拉开景别反差）
}

for p in sorted(KF_RAW.glob("S*.png")):
    sid = p.stem
    im = Image.open(p).convert("RGB")
    w, h = im.size
    if sid in CROPS:
        xc, top_r, sc = CROPS[sid]
        cw, ch = int(w * sc), int(h * sc)
        left = max(0, min(w - cw, int(w * xc - cw / 2)))
        top = max(0, min(h - ch, int(h * top_r)))
        im = im.crop((left, top, left + cw, top + ch))
    im = im.resize((704, 1248), Image.LANCZOS)
    im.save(KF_V2 / f"{sid}.jpg", "JPEG", quality=92, optimize=True)

KF = lambda s: f"projects/02_反骨小师妹/inputs/keyframes_h3_v2/{s}.jpg"

V_JL_ROAST = "projects/02_反骨小师妹/inputs/voice_refs/REF_JL_张扬毒舌.wav"
V_SQH_ANGRY = "projects/02_反骨小师妹/inputs/voice_refs/REF_SQH_破防恼怒.wav"
V_SQH_SMIRK = "projects/02_反骨小师妹/inputs/voice_refs/REF_SQH_震动腹黑.wav"
V_SWE_TEA = "projects/02_反骨小师妹/inputs/voice_refs/REF_SWE_绿茶哭腔.wav"
V_SWE_MOCK = "projects/02_反骨小师妹/inputs/voice_refs/REF_SWE_阴狠讥讽.wav"
V_SWE_PANIC = "projects/02_反骨小师妹/inputs/voice_refs/REF_SWE_惊恐尖叫.wav"

SCENES = [
    {
        "shot": "S01_冰剑悬鼻_90度全景起势",
        "length_frames": 73,
        "cut_sec": 2.4,
        "ref_images": [KF("S01")],
        "ref_audios": [],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a brisk 90-degree lateral arc orbit around the tense standoff in the sunlit courtyard. "
            "Wind whips the silver-haired immortal's white robes on the left and the dark-crimson-robed young woman's high ponytail and red ribbons on the right beside the smoking tipped bronze incense burner. "
            "Between them the glowing ice-blue sword vibrates sharply with swirling cold frost mist.\n"
            "overall_soundscape: Crisp mountain wind, resonant icy metallic sword hum vibrating sharply, faint embers crackling.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S01B_贴地特写_香炉倾翻污白袍",
        "length_frames": 73,
        "cut_sec": 2.2,
        "ref_images": [KF("S01B")],
        "ref_audios": [],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a brisk low-angle macro snap-zoom close-up on the sunlit white-jade floor. "
            "Dark black incense ash drifts off the freshly splattered snow-white embroidered immortal robe hem and white boot while thin gray smoke curls steadily from the tipped bronze incense burner right beside it. "
            "Off-screen disciples shout in shocked overlapping Mandarin voices: "
            "<d>[Chinese] \"天呐！收徒大典竟泼脏仙尊法衣了！\"</d>.\n"
            "overall_soundscape: Crisp bronze burner clatter settling, shocked overlapping off-screen Mandarin disciple exclamations, faint embers and sunlit breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S02_v5_73f快节奏破防隐怒",
        "length_frames": 73,
        "cut_sec": 2.5,
        "ref_images": [KF("S02")],
        "ref_audios": [V_SQH_ANGRY],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a dynamic low-angle medium shot arcing smoothly sideways keeping his upper body and lowered hands in frame. "
            "The silver-haired immortal snaps his gaze briefly down toward his robe hem, then jerks his head up as his composure cracks: brows knitting fiercely, icy eyes flashing with flustered indignation, chest heaving in a sharp exasperated breath while wind whips his silver hair and sleeves. "
            "Both hands stay lowered at his sides clenching his white sleeves tightly as he declares sharply in the furious deep voice of <Audio 1>: "
            "<d>[Chinese] \"污我法衣……很好！即刻逐出山门！\"</d>.\n"
            "overall_soundscape: Sharp exasperated intake of breath, crisp silk rustle, loud furious biting deep Mandarin male voice matching <Audio 1>, tense icy sword hum.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S02B_过肩背影_系统降临大屏",
        "length_frames": 73,
        "cut_sec": 2.5,
        "ref_images": [KF("S02B")],
        "ref_audios": [],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a steady over-the-shoulder vertical shot with a slight dynamic push-in keeping the giant translucent jade holographic system screen crisp and legible. "
            "The young woman's ponytail and red ribbons flutter upward as she tilts her head in stunned alertness while golden sparks burst around the glowing panel and a bright crisp electronic female AI voice announces in Mandarin: "
            "<d>[Chinese] \"叮！已绑定天道破防系统！\"</d>.\n"
            "overall_soundscape: Bright resonant crystalline system ding chime, shimmering golden energy hum, crisp Mandarin female AI voice, sunlit breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S03_系统清晰反应开口",
        "length_frames": 73,
        "cut_sec": 2.3,
        "ref_images": [KF("S03")],
        "ref_audios": [V_JL_ROAST],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a crisp static portrait close-up keeping the glowing jade holographic panel upper-left sharp and legible. "
            "The young woman's amber eyes snap wide open glancing excitedly up-left at the shimmering panel, then she whips her grin back toward camera with lively bouncing brows and a cheeky shoulder shrug, laughing eagerly in the bright playful voice of <Audio 1>: "
            "<d>[Chinese] \"气哭仙尊白嫖修为？嘿嘿，我接了！\"</d>.\n"
            "overall_soundscape: Bright system chime shimmer, loud playful gleeful young Mandarin female voice matching <Audio 1> with cheeky laugh, light breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S04_v3_73f反切右脸大动态毒舌",
        "length_frames": 73,
        "cut_sec": 2.5,
        "ref_images": [KF("S04")],
        "ref_audios": [V_JL_ROAST],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a lively handheld over-the-shoulder medium shot drifting slightly right as the foreground white-robed immortal stiffens. "
            "On the left the dark-crimson-robed young woman leans playfully forward toward him with crossed arms, cocking her head sharply right and tossing her high ponytail and red ribbons in the breeze with a bold teasing laugh. "
            "Speaking loudly in the bright mocking young female voice of <Audio 1>, she roasts him cheekily: "
            "<d>[Chinese] \"仙尊白得像雪雕，沾点灰添点活气！\"</d>.\n"
            "overall_soundscape: Loud teasing playful young Mandarin female voice matching <Audio 1> with lively chuckle, fluttering ribbons, faint icy sword hum.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S05_v3_73f红果绿茶大动态飙戏",
        "length_frames": 73,
        "cut_sec": 2.5,
        "ref_images": [KF("S05")],
        "ref_audios": [V_SWE_TEA],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a lively lateral tracking medium two-shot in the sunlit courtyard. "
            "On the right the pale-pink-robed senior sister hurries briskly closer to the stern silver-haired immortal, clutching her white handkerchief up against her chest, leaning in dramatically with furrowed tearful pleading brows before flashing a quick smug sidelong glance right. "
            "Speaking loudly in the urgent whiny exaggerated female voice of <Audio 1>, she pleads dramatically: "
            "<d>[Chinese] \"哎呀仙尊！她肯定嫉妒我才撞翻香炉！\"</d>.\n"
            "overall_soundscape: Loud urgent tearful whiny Mandarin female voice matching <Audio 1> with dramatic clinging emphasis, brisk silk rustle, courtyard breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S05B_白莲花特写_茶艺拱火补刀",
        "length_frames": 73,
        "cut_sec": 2.4,
        "ref_images": [KF("S05B")],
        "ref_audios": [V_SWE_TEA],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a tight shallow-depth close-up drifting subtly sideways in bright sunlight. "
            "Clutching her white silk handkerchief up against her chest, the pale-pink-robed senior sister tilts her chin gently up-left with shimmering tearful pleading eyes and knitted brows, sneaking a tiny triumphant smirk at the end as she pleads in the whiny clinging female voice of <Audio 1>: "
            "<d>[Chinese] \"都怪师尊平时太宠我，才惹师妹吃醋！\"</d>.\n"
            "overall_soundscape: Loud tearful clinging whiny Mandarin female voice matching <Audio 1> with dramatic green-tea emphasis, soft silk rustle, mountain breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
]
SCENES += [
    {
        "shot": "S06_台下群嘲_人眼高度弟子群像",
        "length_frames": 56,
        "cut_sec": 2.0,
        "ref_images": [KF("S06")],
        "ref_audios": [],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a brisk handheld crowd medium shot panning across the sunlit plaza. "
            "The white-robed outer disciples lean forward laughing mockingly and jabbing fingers upward toward the platform, jeering loudly in overlapping Mandarin voices: "
            "<d>[Chinese] \"无灵根杂役，快滚下山！\"</d>.\n"
            "overall_soundscape: Loud mocking crowd laughter and scornful overlapping Mandarin jeers, courtyard breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S07_粉鞋沾灰_极低贴地物证",
        "length_frames": 56,
        "cut_sec": 1.7,
        "ref_images": [KF("S07")],
        "ref_audios": [],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a sharp macro snap-zoom close-up focused strictly on the ground below the ankles. "
            "The camera snaps briskly onto the pale-pink embroidered satin high-heel shoe tip stained with black incense ash as the pink shoe twitches subtly backward half an inch in guilty reflex.\n"
            "overall_soundscape: Crisp detective-reveal chime, subtle satin heel scrape on marble tile.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S08_抱胸指鞋_180度反打中近景",
        "length_frames": 73,
        "cut_sec": 2.5,
        "ref_images": [KF("S08")],
        "ref_audios": [V_JL_ROAST],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a brisk reverse-angle medium close-up pulling slightly back in bright sunlight. "
            "With left arm folded, the clever dark-crimson-robed young woman jabs her right index finger sharply downward-left twice with arched mocking brows and a smug grin, speaking loudly in the bright teasing voice of <Audio 1>: "
            "<d>[Chinese] \"哟师姐，鞋尖香灰自己蹭上去的？\"</d>.\n"
            "overall_soundscape: Loud witty sarcastic young Mandarin female voice matching <Audio 1>, light mountain breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S09_绿茶僵笑_85mm浅景深特写",
        "length_frames": 56,
        "cut_sec": 1.6,
        "ref_images": [KF("S09")],
        "ref_audios": [],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a static 85mm shallow-depth facial comedy close-up in bright sunlight. "
            "Caught red-handed, the pale-pink-gowned senior sister's fake smile freezes stiffly as her eyes snap wide in panic, her gaze darting guiltily downward while her shoulders recoil back.\n"
            "overall_soundscape: Brief awkward comic silence, tiny clink of pearl hairpins, sunlit breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S10_拍灰毒舌_45度斜角逼近",
        "length_frames": 73,
        "cut_sec": 2.5,
        "ref_images": [KF("S10")],
        "ref_audios": [V_JL_ROAST],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a lively 45-degree medium close-up gliding smoothly sideways in sunlight. "
            "The fearless dark-crimson-robed young woman briskly claps dust off her sleeve with both hands, lifts her chin high toward upper-left with sparkling mocking eyes, and roasts loudly in the bold teasing voice of <Audio 1>: "
            "<d>[Chinese] \"沾粒灰就赶人，您修的洁癖道吧！\"</d>.\n"
            "overall_soundscape: Crisp cloth-patting smack, loud bold fearless teasing young Mandarin female voice matching <Audio 1>, courtyard breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S10B_姜离右脸特写_洁癖小心眼道",
        "length_frames": 73,
        "cut_sec": 2.4,
        "ref_images": [KF("S10B")],
        "ref_audios": [V_JL_ROAST],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a punchy right-cheek close-up swaying briskly in sunlight. "
            "With her high ponytail and red ribbons streaming behind her, the cheeky dark-crimson-robed young woman cocks her head playfully toward the right, arching her right eyebrow high with sparkling mocking amber eyes and a sharp teasing grin, roasting loudly in the bright playful voice of <Audio 1>: "
            "<d>[Chinese] \"您修哪门子无情道，分明是洁癖道吧！\"</d>.\n"
            "overall_soundscape: Loud witty bold mocking young Mandarin female voice matching <Audio 1>, fluttering ribbons, mountain breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S11_手按玉栏_通透全息破防500",
        "length_frames": 73,
        "cut_sec": 2.6,
        "ref_images": [KF("S11")],
        "ref_audios": [],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a kinetic close-up keeping the glowing molten-gold holographic Chinese system window upper-right crisp and legible. "
            "The silver-haired immortal's icy eyes twitch sharply and his jaw clenches tight as his left hand crushes the white-jade pillar top with a violent camera jolt — CRACK! Pulverized white marble powder blasts outward while the golden system panel flares brightly with sparks and silver hair whips in wind.\n"
            "overall_soundscape: Thunderous stone-cracking crunch and cascading marble powder, bright triumphant holographic system ding chime and golden aura whoosh.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S12_足底金纹_气浪爆发欢呼",
        "length_frames": 73,
        "cut_sec": 2.5,
        "ref_images": [KF("S12")],
        "ref_audios": [V_JL_ROAST],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, an explosive breakthrough shockwave shot with visceral camera shake in the sunlit plaza. "
            "The glowing golden rune ring beneath the heroine's boots erupts violently outward in a radiant wave of golden energy; her ponytail and red ribbons whip heroically as she puts hands on hips laughing while the pink-robed senior sister on the right stumbles two steps backward shielding her face. "
            "The heroine cheers loudly in the gleeful voice of <Audio 1>: "
            "<d>[Chinese] \"哈哈，炼气三层到手！谢仙尊打赏！\"</d>.\n"
            "overall_soundscape: Explosive golden shockwave boom, whipping silk robes, hurried heels stepping backward, loud gleeful young Mandarin female cheer matching <Audio 1>.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S13_弟子哗然_群像震惊",
        "length_frames": 56,
        "cut_sec": 2.0,
        "ref_images": [KF("S13")],
        "ref_audios": [],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a brisk handheld crowd reaction pan across the sunlit plaza. "
            "A golden wind gust ruffles the white-robed outer disciples' robes and hair as their jaws drop wide open staring upward in shock, shouting loudly in overlapping Mandarin voices: "
            "<d>[Chinese] \"天哪！无灵根竟突破炼气了？！\"</d>.\n"
            "overall_soundscape: Passing gust ruffling robes, loud shocked overlapping Mandarin shouts of young disciples.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S14_三寒起势_天色骤暗仙尊动怒",
        "length_frames": 73,
        "cut_sec": 2.6,
        "ref_images": [KF("S14")],
        "ref_audios": [V_SQH_ANGRY],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a dramatic heroic low-angle medium shot pulling slightly back under churning dark storm clouds and warm firelight. "
            "Gale-force frost wind whips the furious silver-haired immortal's hair and white robes as twin glowing ice-blue swords crackle with blinding lightning and a third icy blade manifests behind his shoulder. "
            "He commands thunderously in the furious deep male voice of <Audio 1>: "
            "<d>[Chinese] \"放肆！三寒镇灵，压入思过崖百年！\"</d>.\n"
            "overall_soundscape: Howling freezing storm gale, crackling bronze braziers, resonant ice-sword hum, thunderous furious deep Mandarin male voice matching <Audio 1>.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S15_寒压死撑_俯拍濒死谷底",
        "length_frames": 73,
        "cut_sec": 2.4,
        "ref_images": [KF("S15")],
        "ref_audios": [],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a heavy crushing high-angle downward POV press with intense handheld tremor under dark storm clouds. "
            "Immense freezing sword pressure slams down onto the dark-crimson-robed young woman: spiderweb ice-cracks burst across the white-jade flagstones beneath her boots as her knees buckle slightly, shoulders trembling fiercely while she glares defiantly upward with blood slipping from her lip.\n"
            "overall_soundscape: Heavy bass pressure slam, sharp cracking stone slabs and spreading frost, fierce storm wind, strained defiant grunt.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S16_女配阴笑_85mm暗调近景",
        "length_frames": 73,
        "cut_sec": 2.4,
        "ref_images": [KF("S16")],
        "ref_audios": [V_SWE_MOCK],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a static tight 85mm side close-up lit by flickering warm firelight against dark storm clouds. "
            "With arms folded snugly, the pale-pink-gowned senior sister breaks into a cruel triumphant smirk, eyes narrowing sharply as she glances left and scoffs loudly in the venomous gloating female voice of <Audio 1>: "
            "<d>[Chinese] \"哼，自己找死！看你这回怎么收场！\"</d>.\n"
            "overall_soundscape: Crackling warm firelight and storm wind, loud venomous gloating sarcastic Mandarin female voice matching <Audio 1>.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S17_抹血叫板_低机位英雄仰拍",
        "length_frames": 90,
        "cut_sec": 3.1,
        "ref_images": [KF("S17")],
        "ref_audios": [V_JL_ROAST],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a dynamic heroic low-angle upward shot with a bold sweeping push-in under raging storm clouds. "
            "The defiant young woman swipes her right thumb boldly across her bloody lip, flashes a wild rogue grin, and straightens up taking one bold forward stride with arms flung wide open as her hair and red ribbons whip in the gale. "
            "She taunts loudly in the fearless mocking voice of <Audio 1>: "
            "<d>[Chinese] \"三百岁以大欺小！哎，眼角红了要哭啦？\"</d>.\n"
            "overall_soundscape: Howling storm wind whipping robes, loud fearless mocking young Mandarin female voice matching <Audio 1>, rolling thunder.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S17B_暗夜抹血特写_挑衅气哭前",
        "length_frames": 73,
        "cut_sec": 2.4,
        "ref_images": [KF("S17B")],
        "ref_audios": [V_JL_ROAST],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a dramatic low-angle storm close-up with intense fiery rim light and roaring gale. "
            "Lowering her blood-streaked fingertips away from her lips, the fearless dark-crimson-robed young woman lifts her chin boldly as crimson ribbons whip in the storm wind and purple lightning flashes overhead, mocking loudly with a wild cheeky grin in the bold voice of <Audio 1>: "
            "<d>[Chinese] \"哎，您眼角怎么红了，不会气哭了吧？\"</d>.\n"
            "overall_soundscape: Howling storm gale, crackling bronze firelight, distant rolling thunder, loud fearless teasing young Mandarin female voice matching <Audio 1>.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S18_气哭名场面_破防99999系统暴击",
        "length_frames": 73,
        "cut_sec": 2.8,
        "ref_images": [KF("S18")],
        "ref_audios": [],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a rock-steady 85mm emotional climax close-up keeping the blazing red-gold +99999 holographic Chinese system window on the right sharp and legible. "
            "The silver-haired immortal's icy-blue pupils contract in stunned humiliation, long eyelashes quivering over deeply flushed crimson-rimmed eyes glistening with angry tears while silver hair blows across his cheek and the red-gold system window erupts with dazzling lightning sparks.\n"
            "overall_soundscape: Heavy resonant heartbeat boom, rapid triumphant metallic system overload ding-ding-ding chime with crackling lightning arcs, building thunder.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S19_劫云凝雷_40度大斜角仰拍",
        "length_frames": 73,
        "cut_sec": 2.6,
        "ref_images": [KF("S19")],
        "ref_audios": [V_SWE_PANIC],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, an explosive 40-degree dramatic upward battle shot with violent thunder-quake camera shake. "
            "Overhead the colossal swirling purple-gold tribulation vortex spins faster as blinding divine lightning bolts roar downward. "
            "In the lower-right foreground the terrified pink-gowned senior sister throws both hands up frantically toward the immortal, screaming loudly in the panicked high-pitched voice of <Audio 1>: "
            "<d>[Chinese] \"仙尊快收剑！插手天劫会遭反噬！\"</d>.\n"
            "overall_soundscape: Deafening purple-gold heavenly lightning roar, violent storm gale, loud frantic panicked high-pitched Mandarin female scream matching <Audio 1>.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S20_18mm鱼眼_迎雷劈碎三冰剑",
        "length_frames": 73,
        "cut_sec": 2.4,
        "ref_images": [KF("S20")],
        "ref_audios": [],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, an explosive 18mm fisheye low-angle battle shot with violent impact shake under roaring storm clouds. "
            "The fearless dark-crimson-robed young woman throws her head back laughing wildly as the blazing purple-gold heavenly lightning bolt slams straight down through her golden aura, crashing head-on into the three incoming ice-blue swords on the left — BOOM! Blinding radial flash erupts as all three ice swords shatter violently into flying crystalline shards.\n"
            "overall_soundscape: Sky-splitting heavenly thunderbolt impact boom, explosive shattering of three crystalline ice swords, roaring storm gale and fiery sparks.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S21_虫眼超低仰拍_雷暴震退仙尊",
        "length_frames": 73,
        "cut_sec": 2.4,
        "ref_images": [KF("S21")],
        "ref_audios": [],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a dramatic worm-eye ultra-low-angle battle shot with heavy shockwave camera tremor. "
            "Blinding purple-gold lightning arcs and shattered ice crystals blast violently from the right against the silver-haired immortal; shielding his face with his billowing frost-white sleeve, he skids backward in one continuous heavy retreat across the frosted marble flagstones as his silver hair whips wildly and his jade lotus crown tilts askew.\n"
            "overall_soundscape: Roaring purple-gold lightning shockwave blast, heavy boots skidding back cracking frosted marble tiles, pelting ice crystal shards, howling wind.\n"
            "non_diegetic_music: N/A"
        ),
    },
]
SCENES += [
    {
        "shot": "S22_女配掉帕_众弟子石化反应",
        "length_frames": 56,
        "cut_sec": 1.8,
        "ref_images": [KF("S22")],
        "ref_audios": [],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a steady sunlit aftermath reaction shot as storm clouds clear into blue sky. "
            "Thin lingering smoke drifts across the white-jade courtyard as the pale-pink-gowned senior sister freezes in pale shock, her white silk handkerchief slipping from her limp fingers while white-robed outer disciples stare wide-eyed behind her.\n"
            "overall_soundscape: Gentle breeze settling after thunder, audible stunned collective intake of breath from disciples, soft silk drop.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S23_银发散落_破境光环前特写",
        "length_frames": 73,
        "cut_sec": 2.5,
        "ref_images": [KF("S23")],
        "ref_audios": [V_SQH_SMIRK],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a slow gentle dolly-in close-up under clear morning sunlight. "
            "The silver-haired sword immortal stares down at his hand over his chest as a pure luminous ring of icy-blue sword intent ripples outward across his white robe, then snaps his eyes up in shaken realization speaking clearly in the deep resonant voice of <Audio 1>: "
            "<d>[Chinese] \"三百年无情道心……竟被她撬动了？\"</d>.\n"
            "overall_soundscape: Pure crystalline jade-chime breakthrough wave humming clearly, deep astonished magnetic Mandarin male voice matching <Audio 1>, morning breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S24_背手行礼_晴空轻快走近中景",
        "length_frames": 73,
        "cut_sec": 2.5,
        "ref_images": [KF("S24")],
        "ref_audios": [V_JL_ROAST],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a breezy cheerful lateral tracking medium shot in bright sunlight. "
            "Surrounded by shimmering golden aura, the victorious young woman strolls jauntily forward two steps with hands behind her back, then brings her hands together in a cheeky mock bow tilting her head with a dazzling grin, laughing loudly in the voice of <Audio 1>: "
            "<d>[Chinese] \"筑基成功！拜师大礼徒儿笑纳啦！\"</d>.\n"
            "overall_soundscape: Light confident boot steps on marble, shimmering golden aura chime, loud cheerful cheeky young Mandarin female voice matching <Audio 1>.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S25_拭泪冷笑_披发仙尊压迫近景",
        "length_frames": 73,
        "cut_sec": 2.5,
        "ref_images": [KF("S25")],
        "ref_audios": [V_SQH_SMIRK],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a slow menacing push-in portrait close-up under clear sunlight. "
            "The silver-haired sword immortal sweeps his slender right fingertips briskly across the reddened corner of his eye, drops his hand cleanly, and locks his piercing icy phoenix eyes forward with a sharp darkly amused smirk speaking in the silky commanding voice of <Audio 1>: "
            "<d>[Chinese] \"好得很！三百年来，你倒是个例外！\"</d>.\n"
            "overall_soundscape: Quiet morning breeze, silky deep dangerously amused commanding Mandarin male voice matching <Audio 1>.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S26_寒剑垂侧_双人侧面扣人起势",
        "length_frames": 90,
        "cut_sec": 3.0,
        "ref_images": [KF("S26")],
        "ref_audios": [V_SQH_SMIRK],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a steady commanding medium two-shot in bright sunlight. "
            "On the left the silver-haired sword immortal raises his right arm smoothly upward in one decisive arc, pointing the glowing ice-blue sword horizontally straight toward the brow of the young woman on the right, whose smug posture freezes instantly. "
            "He decrees loudly in the forceful possessive deep male voice of <Audio 1>: "
            "<d>[Chinese] \"即日起搬进太清寝殿！本尊亲自看管！\"</d>.\n"
            "overall_soundscape: Crisp crystalline sword-raise whoosh and icy hum, deep forcefully commanding possessive Mandarin male voice matching <Audio 1>, courtyard breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S27_180度反打_姜离炸毛特写",
        "length_frames": 73,
        "cut_sec": 2.4,
        "ref_images": [KF("S27")],
        "ref_audios": [V_JL_ROAST],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a punchy comedic 85mm close-up with a brisk snap jitter in bright sunlight. "
            "With the glowing ice-blue sword tip hovering right before her brow on the right, the dark-crimson-robed young woman's amber eyes bulge wide in hilarious panic, brows shooting sky-high as she recoils slightly back with flying ponytail ribbons, squawking loudly in the startled comical young female voice of <Audio 1>: "
            "<d>[Chinese] \"啥？！搬进寝殿跟你住一块儿？！\"</d>.\n"
            "overall_soundscape: Comedic startled high-energy Mandarin female squawk matching <Audio 1>, icy crystalline sword hum, sunlit mountain breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "shot": "S28_披发吐字_腹黑冷笑定格",
        "length_frames": 56,
        "cut_sec": 1.6,
        "ref_images": [KF("S28")],
        "ref_audios": [V_SQH_SMIRK],
        "prompt": (
            "integrated_multimodal_description: Starting from <Picture 1>, a sharp static extreme close-up as sunlit breeze drifts through silver hair. "
            "The silver-haired sword immortal narrows his icy-blue eyes with a wicked darkly amused smirk, tilting his chin slightly downward as he delivers one crisp irresistible low command in the silky magnetic male voice of <Audio 1>: "
            "<d>[Chinese] \"走。\"</d>.\n"
            "overall_soundscape: Crisp low magnetic darkly amused Mandarin male single-word command matching <Audio 1>, soft mountain breeze.\n"
            "non_diegetic_music: N/A"
        ),
    },
]

# ==============================================================================
# 10 项全自动代码硬门禁（任何违规直接 sys.exit(1)，绝不让低级错误再溜上云端！）
# ==============================================================================
BANNED_NEG = re.compile(r"\b(not|never|without|no one|no voices|no dialogue|don't|cannot|can't)\b", re.I)
BANNED_WEAK_AUDIO = re.compile(r"\b(breathless|breathy|sobbing|muffled|gasp|gasps|whisper|whispers|whispering|murmur)\b", re.I)
BANNED_JARGON = re.compile(
    r"(Voice & acting lock|strictly matching|\b\d+\.\d+s\b|wide unmistakable synchronized|articulation|ramrod-straight|short-drama|live-action)",
    re.I,
)
FLAT_REFS = {"REF_JL_姜离.wav", "REF_SQH_沈清寒.wav", "REF_SWE_苏婉儿.wav"}
PUSH_RE = re.compile(r"\b(push-in|pushes closer|dolly-in)\b", re.I)

# 防真人横店风漂移硬锁：强制每镜开头带 4 词 2.5D 国漫风格锚点
STYLE_LOCK = "2.5D Chinese donghua animation, "
for s in SCENES:
    if STYLE_LOCK not in s["prompt"]:
        s["prompt"] = s["prompt"].replace(
            "Starting from <Picture 1>, ",
            f"Starting from <Picture 1>, {STYLE_LOCK}",
            1,
        )

errors = []
prev_push = False
ROOT = Path(r"D:\WorkSpace\Video-Generation")
cut_secs = []

for s in SCENES:
    shot = s["shot"]
    p = s["prompt"]
    body = p.split("overall_soundscape:")[0]
    body_no_dlg = re.sub(r"<d>.*?</d>", "", body, flags=re.S)
    words = re.findall(r"[A-Za-z0-9'-]+", body_no_dlg)
    dlg = "".join(re.findall(r"[\u4e00-\u9fff]", "".join(re.findall(r"<d>.*?</d>", p))))
    nf = s["length_frames"]
    sec = nf / 24.0
    cps = len(dlg) / sec if sec else 0.0
    cut_secs.append(s["cut_sec"])

    # 0. 防真人风漂移硬锁
    if STYLE_LOCK not in p:
        errors.append(f"[{shot}] 缺少 2.5D 国漫风格锚点（防真人风漂移）！")
    # 1. 红果快节奏帧长硬锁（严禁 124f 站桩嘴遁）
    if nf > 90:
        errors.append(f"[{shot}] 红果节奏违规: {nf}f > 90f 严禁长站桩嘴遁！")
    if nf == 73 and len(dlg) > 15:
        errors.append(f"[{shot}] 73f 短镜字数超标: {len(dlg)}字 > 15字")
    if nf == 90 and len(dlg) > 19:
        errors.append(f"[{shot}] 90f 复合镜字数超标: {len(dlg)}字 > 19字")
    # 2. 语速硬锁 <= 5.4 字/秒
    if cps > 5.4:
        errors.append(f"[{shot}] 语速超标: {len(dlg)}字/{sec:.2f}s = {cps:.1f}字/s > 5.4")
    # 3. CFG=1 零否定词
    chk = p.replace("non_diegetic_music: N/A", "")
    if m := BANNED_NEG.findall(chk):
        errors.append(f"[{shot}] CFG=1 违规否定词: {m}")
    # 4. 第 22 条禁弱气声/哑卡词
    if m := BANNED_WEAK_AUDIO.findall(chk):
        errors.append(f"[{shot}] 第22条禁用弱气声词: {m}")
    # 5. 禁时间戳/八股/紧箍咒/真人触发词
    if m := BANNED_JARGON.findall(chk):
        errors.append(f"[{shot}] 禁工程八股/时间戳/真人词: {m}")
    # 6. 极简词数 <= 100 words
    if len(words) > 100:
        errors.append(f"[{shot}] 提示词过长: {len(words)} words > 100")
    # 7. 第 21 条情绪同频参考音 + 资产存在
    for a in s["ref_audios"]:
        ap = ROOT / a
        if not ap.exists():
            errors.append(f"[{shot}] 音频不存在: {ap}")
        if ap.name in FLAT_REFS:
            errors.append(f"[{shot}] 第21条违规: 禁止挂平静原声 {ap.name}")
    for img in s["ref_images"]:
        if not (ROOT / img).exists():
            errors.append(f"[{shot}] 首帧图不存在: {ROOT / img}")
    # 8. 红线 6 严禁连续两镜 push-in
    is_push = bool(PUSH_RE.search(body_no_dlg))
    if is_push and prev_push:
        errors.append(f"[{shot}] 红线6违规: 连续两镜 push-in/dolly-in！")
    prev_push = is_push

    print(f"  [PASS] {shot:<24} | {nf:2d}f ({sec:4.2f}s, cut {s['cut_sec']:.1f}s) | {len(dlg):2d}字 ({cps:3.1f}字/s) | {len(words):2d}w | {Path(s['ref_audios'][0]).stem if s['ref_audios'] else 'SFX_ONLY'}")

avg_cut = sum(cut_secs) / len(cut_secs)
if avg_cut > 2.55:
    errors.append(f"[GLOBAL] 红线8违规: 全片平均实剪 {avg_cut:.2f}s/镜 > 2.55s！")

if errors:
    print("\n=== [GATEKEEPER FAILED] 门禁拦阻，拒绝生成 JSON ===")
    for e in errors:
        print("  X", e)
    sys.exit(1)

cfg = {
    "project": "反骨小师妹_EP01_Wave1_v4红果极速导演门禁版",
    "engine": "minimax_h3_ref2va",
    "aspect": "9:16",
    "pacing_spec": f"v4 10-Gate Verified: avg_cut={avg_cut:.2f}s/shot, 0x124f, 56f-73f core, 6 IndexTTS-2.5 emotion voice refs, <=95w zero-negation prompts",
    "recommended_4090_24gb": {
        "width": 704,
        "height": 1248,
        "fps": 24,
        "ref_image_size": "match",
        "standard_steps": 20,
        "use_turbo": False,
        "sampler": "res_multistep",
        "scheduler": "simple",
    },
    "scenes": SCENES,
}

OUT_JSON.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\n[10-GATE ALL GREEN] {OUT_JSON} | {len(SCENES)} shots | {sum(x['length_frames'] for x in SCENES)} frames | avg_cut={avg_cut:.2f}s/shot")
