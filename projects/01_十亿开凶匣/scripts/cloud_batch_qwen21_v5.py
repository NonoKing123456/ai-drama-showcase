#!/usr/bin/env python3
"""
Qwen-Image 2.1 云端 ComfyUI 批量抽卡脚本（《十亿开凶匣》v5.1 9镜纵深同框版）
用法（云端 4090 上运行，或本地经端口映射运行）：
  python batch_qwen21_v5.py --mode turbo --shots M01,M04,M07 --count 2
  python batch_qwen21_v5.py --mode std --shots all --count 2 --width 1088 --height 1920
"""
import argparse, json, random, sys, time, urllib.request
from pathlib import Path

API = "http://127.0.0.1:6006"
TURBO_SIGMAS = "1.0, 0.978453, 0.95418, 0.926626, 0.89508, 0.845148, 0.704534, 0.414568, 0"
ASSETS = {
    "E": "env_sky_auction_hall.png",       # 1152x2048 (9:16 竖屏底图，固定当 image_1 防画幅漂移!)
    "H": "hero_jiangsha_4view_master.png", # 女主谢绛雪四视图
    "L": "villain_lin_4view_master.png",   # 反派林少四视图
    "B": "prop_forbidden_casket.png",      # 紫檀封条凶匣
}
STYLE = (
    "2.5D国风半厚涂3D电影级动画静帧，9:16竖屏，暗调高质感PBR丝绒、黑曜石与古金材质，"
    "绝美东方动漫人物五官比例，电影级体积光与清晰笔触，无塑料油腻高光，无任何文字字幕水印。"
)

# 每个镜头固定把 E (9:16 密室) 放第一位作为 <image1>，其余参考图按顺序映射为 <image2>, <image3>, <image4>
SHOTS = [
    ("M01", "推镖逼匣_纵深同框", ["E", "H", "L", "B"],
     "{S} 暴雨夜顶层黑市VIP闭门验货密室中全景纵深构图，场景建筑、暗黑大理石与暴雨落地窗严格延续<image1>，窗外冷蓝闪电。"
     "画面中央黑曜石验货台上立着贴满十字暗金封条的漆黑紫檀凶匣（严格采用<image4>外观）；"
     "画面左前方穿玄黑西装戴古金腕表的年轻男子（严格采用<image3>的外貌、发型与服装）正嚣张推开身旁一名黑衣墨镜保镖、大步逼向中央凶匣，右手轻指凶匣斜睨右后方；"
     "画面右后方穿暗绛红金绣长裙的女性（严格采用<image2>的外貌、发饰与服装）抱臂冷眼直视他；左后方厚重门边另有一名黑衣保镖警戒。严格保持唯一女主与唯一林少，绝无分身。"),
    ("M02", "冷笑激将_过肩正反打", ["E", "H", "L"],
     "{S} 9:16竖屏过肩纵深近景正反打，背景延续<image1>暗黑暴雨密室。画面左下方前景为浅景深虚化的玄黑西装男性肩背（参考<image3>）；"
     "焦点锐利锁死在中右景的唯一女性角色（严格采用<image2>的外貌、冷琥珀眼瞳、唯一白玉雕龙古金长簪与暗绛红金绣丝绒立领长裙），"
     "她微抬下巴直视前景对手，唇角勾起极冷讥讽弧度，珍珠流苏垂落清晰，哑光瓷肌质感，窗外冷蓝雨光勾勒轮廓。头上严格只有一根白玉雕龙发簪。"),
    ("M03", "俯身猛撕_中近景起幅", ["E", "L", "B", "H"],
     "{S} 侧上方俯拍中近景，场景延续<image1>。画面左侧穿玄黑定制西装的年轻男子（严格采用<image2>的外貌、发型与黑色西装，袖口为黑色西装）"
     "正俯身探向中央黑曜石验货台上的漆黑紫檀凶匣（严格采用<image3>），他戴古金机械腕表的左手五指已死死攥住凶匣顶部的暗金古篆纸封条发力欲撕，嘴角狂妄嗤笑；"
     "画面右侧远景虚化处隐约可见暗绛红长裙女性身影（参考<image4>）冷眼旁观；暖金顶灯照亮封条纹理。"),
    ("M04", "炮弹击飞_低机位爆发", ["E", "L", "B"],
     "{S} 低机位超广角动态强冲击画面，场景延续<image1>。右侧黑曜石台上已掀开的紫檀凶匣（严格采用<image3>）内轰然喷涌出一条狰狞狂暴的墨黑猩红怨煞黑龙浓雾，如炮弹般直线扑向画面左侧；"
     "左侧穿玄黑西装的林少（严格采用<image2>外貌与西装）被黑煞气浪狠狠掀离地面向大理石柱倒飞摔去、满脸骇然；后景两名黑衣保镖同时被冲击波掀翻；"
     "顶灯爆闪熄灭，后方巨幅暴雨落地窗玻璃炸出大片蛛网裂纹，强动态张力。"),
    ("M05", "濒死绝境_过山车谷底", ["E", "L"],
     "{S} 极度压迫感的9:16纵向深度构图，场景为玻璃炸裂的暴雨夜暗黑密室<image1>。画面中下方，狼狈跌退至裂纹落地窗墙角的年轻男子（严格采用<image2>外貌与凌乱玄黑西装）"
     "背靠碎裂玻璃退无可退，惨白冷汗满面、丹凤眼极度圆睁惊恐仰视上方；画面正上方至前景压顶扑下一颗庞大狰狞的墨黑猩红怨煞黑龙巨首，"
     "猩红竖瞳凶光毕露、血盆獠牙大口距林少面门仅剩三寸，浓黑阴影吞没他半张脸，窒息绝望濒死感拉满。"),
    ("M06", "千钧亮瞳拔簪_救场前奏", ["E", "H"],
     "{S} 胸上近景微仰高光特写，背景延续<image1>暗黑暴雨密室。画面严格只有唯一女性角色（严格采用<image2>外貌与暗绛红金绣长裙）："
     "几缕狂暴猩红墨黑雾丝高速掠过她冷白脸颊，她的冷琥珀眼瞳深处轰然亮起璀璨旋转的熔金色太古玄门符纹；"
     "她唇角微勾极冷杀意，纤白右手稳稳捏住发间唯一一根白玉雕龙古金长簪正干脆利落向外抽出，玉簪已迸发耀眼暗金流光，乌黑长发迎风扬起。头顶不残留第二根发簪。"),
    ("M07", "闪身护前秒杀_过山车爆顶", ["E", "H", "L", "B"],
     "{S} 18mm超广角极低机位纵深高潮同框，场景延续<image1>。画面左下方前景为抱头瘫倒在碎玻璃大理石地上的玄黑西装林少背影（参考<image3>）；"
     "画面中央核心，谢绛雪（严格采用<image2>外貌、暗绛红高开叉金绣长裙与散开狂舞的及腰黑长直发）已闪身挡在林少身前，右手高执绽放耀眼金光的白玉雕龙簪果断凌空向下猛点；"
     "巨大的璀璨暗金太古八卦剑纹法阵自空中轰然压下，将咆哮挣扎的墨黑猩红黑龙硬生生摁回下方紫檀凶匣（参考<image4>）中，金黑光影剧烈对冲。"),
    ("M08", "高跟压手求饶_俯拍压迫", ["E", "L", "H"],
     "{S} 高角度俯拍纵深压迫构图，场景延续狼藉暗黑密室<image1>。画面右侧前景严格仅露出膝下局部（参考<image3>的暗绛红金绣高开叉裙摆下摆与10cm黑金尖头细高跟），"
     "一只纤细黑金细高跟正威严踩定在画面中下大理石地面上，距离林少颤抖撑地的手背仅三寸、鞋底漾开一圈淡暗金灵纹（前景不出现女性上半身或第二张人脸）；"
     "画面中左侧瘫跪在地的年轻男子（严格采用<image2>外貌与凌乱黑西装）冷汗湿透碎发、红眼眶惨白绝望地仰望右上方苦苦哀求。"),
    ("M09", "过肩逼问劈屏_极低仰拍", ["E", "H", "L"],
     "{S} 极低角度过肩仰拍终极压迫构图，场景延续<image1>。画面左下方前景为浅景深虚化的瘫跪男子仰头黑发后脑勺（参考<image3>）；"
     "画面中上方核心被居高临下的唯一女性角色（严格采用<image2>外貌、散开飘扬黑长直与暗绛红金绣丝绒长裙）彻底占据，"
     "身后飘散暗金余烬与窗外冷蓝闪电勾勒绝美逆光轮廓，她眼神冷冽充满杀意低睨下方，纤白右手在胸前横执流光未熄的白玉雕龙古金长簪蓄势欲劈，压迫感封神。"),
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
    enc_inputs = {
        "clip": ["2", 0], "vae": ["3", 0],
        "prompt": prompt, "negative_prompt": "", "resolution": res_budget,
    }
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
        latent_out = ["11", 0]
    else:
        wf["11"] = {"class_type": "KSampler", "inputs": {
            "model": ["4", 0], "positive": ["5", 0], "negative": ["5", 1], "latent_image": ["6", 0],
            "seed": seed, "steps": 25, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0,
        }}
        latent_out = ["11", 0]

    wf["12"] = {"class_type": "VAEDecode", "inputs": {"samples": latent_out, "vae": ["3", 0]}}
    wf["13"] = {"class_type": "SaveImage", "inputs": {"images": ["12", 0], "filename_prefix": prefix}}
    return wf


def submit_and_wait(api: str, wf: dict, timeout_s: int = 300) -> list[str]:
    req = urllib.request.Request(f"{api}/prompt", data=json.dumps({"prompt": wf}).encode("utf-8"), headers={"Content-Type": "application/json"})
    resp = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
    pid = resp["prompt_id"]
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        h = json.loads(urllib.request.urlopen(f"{api}/history/{pid}", timeout=15).read().decode("utf-8"))
        if pid in h:
            item = h[pid]
            st = item.get("status", {})
            if st.get("status_str") == "error":
                raise RuntimeError(f"ComfyUI execution error: {json.dumps(st, ensure_ascii=False)[:800]}")
            imgs = []
            for out in item.get("outputs", {}).values():
                for im in out.get("images", []):
                    imgs.append(im["filename"])
            return imgs
        time.sleep(1.5)
    raise TimeoutError(f"Prompt {pid} timed out after {timeout_s}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default=API)
    ap.add_argument("--mode", choices=["turbo", "std"], default="turbo")
    ap.add_argument("--shots", default="M01,M04,M07", help="Comma-separated shot IDs or 'all'")
    ap.add_argument("--count", type=int, default=2, help="Seeds per shot")
    ap.add_argument("--width", type=int, default=1088)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--res-budget", type=int, default=1024, help="Reference image encode resolution budget (1024 or 1536)")
    args = ap.parse_args()

    wanted = None if args.shots.lower() == "all" else {s.strip().upper() for s in args.shots.split(",") if s.strip()}
    selected = [s for s in SHOTS if wanted is None or s[0] in wanted]
    print(f"=== Qwen-Image 2.1 Batch | mode={args.mode} | {len(selected)} shots x {args.count} = {len(selected)*args.count} imgs | {args.width}x{args.height} ===")

    for sid, label, refs, tmpl in selected:
        prompt = tmpl.format(S=STYLE)
        for k in range(1, args.count + 1):
            seed = random.randint(1, 2**48 - 1)
            prefix = f"qwen21_v5/{args.mode}/{sid}_{label}_v{k}"
            t0 = time.time()
            wf = build_workflow(args.mode, refs, prompt, args.width, args.height, args.res_budget, seed, prefix)
            imgs = submit_and_wait(args.api, wf)
            dt = time.time() - t0
            print(f"  [OK] {sid}_{label} #{k} ({args.mode}, seed={seed}) -> {imgs} in {dt:.1f}s", flush=True)


if __name__ == "__main__":
    main()
