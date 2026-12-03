#!/usr/bin/env python3
"""
将《十亿开凶匣》v5.1 红果过山车版的 4 大母版 + 3 条音色参考 + 9 镜纵深同框首帧节点
全部预置到指定即梦画布（不自动运行，0 积分，打开网页端直接手动点击免费按钮抽卡！）
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT_ID = "9f1ca22b-466e-4f7a-8364-2c2b8130d5a6"


def run_cli(args: list[str], retries: int = 3) -> dict:
    last_err = None
    for attempt in range(1, retries + 1):
        p = subprocess.run(["dreamina-canvas"] + args, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode == 0:
            return json.loads(p.stdout)
        last_err = f"CLI failed ({p.returncode}) try {attempt}/{retries}: {' '.join(args)}\nSTDOUT: {p.stdout}\nSTDERR: {p.stderr}"
        if attempt < retries:
            time.sleep(2)
    raise RuntimeError(last_err)


def existing_title_map(pid: str) -> dict[str, str]:
    res = run_cli(["node", "ls", "--project-id", pid, "--limit", "50"])
    return {it.get("title", ""): it["nodeId"] for it in res.get("data", {}).get("items", []) if it.get("title")}


def upload_and_create(pid: str, existing: dict[str, str], media_type: str, file_path: Path, title: str, x: float, y: float) -> str:
    if title in existing:
        nid = existing[title]
        print(f"  [REUSE  {media_type:5s}] {title} -> {nid}")
        return nid
    up = run_cli([
        "resource", "upload",
        "--project-id", pid,
        "--file", str(file_path),
        "--type", media_type,
        "--name", title,
    ])
    d = up.get("data", {})
    res_id = d.get("resourceId") or (d.get("resource") or {}).get("resourceId")
    if not res_id:
        raise RuntimeError(f"Unexpected upload response: {up}")
    node_args = [
        "node", "create", media_type,
        "--project-id", pid,
        "--title", title,
        "--import-kind", "local_upload",
        "--resource-id", res_id,
        "--x", str(x),
        "--y", str(y),
    ]
    nd = run_cli(node_args)
    nd_d = nd.get("data", {})
    nid = nd_d.get("nodeId") or (nd_d.get("node") or {}).get("nodeId")
    if not nid:
        raise RuntimeError(f"Unexpected node create response: {nd}")
    existing[title] = nid
    print(f"  [UPLOAD {media_type:5s}] {title} -> {nid} (res={res_id[:8]}...)")
    return nid


def create_shot_node(pid: str, existing: dict[str, str], title: str, model: str, resolution: str, ref_nids: list[str], prompt: str, x: float, y: float) -> str:
    if title in existing:
        nid = existing[title]
        print(f"  [REUSE  SHOT ] {title} -> {nid}")
        return nid
    args = [
        "node", "create", "image",
        "--project-id", pid,
        "--title", title,
        "--mode", "i2i",
        "--model", model,
        "--ratio", "9:16",
        "--resolution", resolution,
        "--count", "1",
        "--prompt", prompt,
        "--x", str(x),
        "--y", str(y),
    ]
    for nid in ref_nids:
        args += ["--ref", f"node:{nid}"]
    nd = run_cli(args)
    nd_d = nd.get("data", {})
    nid = nd_d.get("nodeId") or (nd_d.get("node") or {}).get("nodeId")
    if not nid:
        raise RuntimeError(f"Unexpected shot node response: {nd}")
    existing[title] = nid
    print(f"  [SHOT READY  ] {title} -> {nid} (refs={len(ref_nids)})")
    return nid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project-id", default=PROJECT_ID)
    ap.add_argument("--model", default="seedream_5.5")
    ap.add_argument("--resolution", default="2K")
    args = ap.parse_args()
    pid = args.project_id

    existing = existing_title_map(pid)
    print(f"=== [1/3] 上传/复用 4 大视觉母版（0 积分）到画布 {pid} ===")
    n_hero = upload_and_create(pid, existing, "image", ROOT / "inputs/hero_jiangsha_4view_master.png", "母版_女主谢绛雪", 0, 0)
    n_lin = upload_and_create(pid, existing, "image", ROOT / "inputs/villain_lin_4view_master.png", "母版_反派林少", 460, 0)
    n_hall = upload_and_create(pid, existing, "image", ROOT / "inputs/env_sky_auction_hall.png", "母版_VIP闭门验货密室", 920, 0)
    n_box = upload_and_create(pid, existing, "image", ROOT / "inputs/prop_forbidden_casket.png", "母版_紫檀封条凶匣", 1380, 0)

    print("\n=== [2/3] 上传/复用 3 条角色情绪音色参考（0 积分） ===")
    n_v_hero = upload_and_create(pid, existing, "audio", ROOT / "inputs/h3_r2v_pack/REF_hero_jiangsha_voice.wav", "音色_女帝谢绛雪", 0, 520)
    n_v_lin1 = upload_and_create(pid, existing, "audio", ROOT / "inputs/h3_r2v_pack/REF_villain_lin_voice.wav", "音色_林少狂妄", 460, 520)
    n_v_lin2 = upload_and_create(pid, existing, "audio", ROOT / "inputs/h3_r2v_pack/REF_villain_lin_terrified.wav", "音色_林少惊恐求饶", 920, 520)

    H = f"{{{{node:{n_hero}}}}}"
    L = f"{{{{node:{n_lin}}}}}"
    E = f"{{{{node:{n_hall}}}}}"
    B = f"{{{{node:{n_box}}}}}"
    STYLE = "2.5D国风半厚涂3D电影级动画静帧，9:16竖屏，暗调高质感PBR丝绒、黑曜石与古金材质，无塑料油腻高光，无任何文字字幕水印。"

    shots = [
        (
            "M01_推镖逼匣_纵深同框全景",
            [n_hero, n_lin, n_hall, n_box],
            f"{STYLE} 暴雨夜顶层黑市VIP闭门验货密室中全景纵深构图，环境延续{E}，窗外倾盆暴雨冷蓝闪电。画面中央黑曜石验货台上立着贴满十字暗金封条的漆黑紫檀凶匣{B}；画面左前方穿玄黑西装戴古金腕表的年轻男子（严格仅采用{L}的外貌、发型与服装）正嚣张推开身旁一名黑衣墨镜保镖、大步逼向中央凶匣，右手轻指凶匣斜睨右后方；画面右后方穿暗绛红金绣长裙的女性（严格仅采用{H}的外貌、发饰与服装）抱臂冷眼直视林少；左后方厚重门边另有一名黑衣保镖警戒。严格保持唯一女主与唯一林少，绝不出现分身。",
        ),
        (
            "M02_冷笑激将_过肩纵深正反打",
            [n_hero, n_lin, n_hall],
            f"{STYLE} 9:16竖屏过肩纵深近景正反打，场景延续{E}暗黑暴雨密室。画面左下方前景为浅景深虚化的玄黑西装男性肩背（对应{L}）；焦点锐利锁死在中右景的唯一女性角色（严格仅采用{H}的外貌、冷琥珀眼瞳、唯一白玉雕龙古金长簪与暗绛红金绣丝绒立领长裙），她微抬下巴直视前景对手，唇角勾起一丝极冷讥讽弧度，珍珠流苏垂落清晰，哑光瓷肌质感，窗外冷蓝雨光勾勒轮廓。严禁头顶多出第二根发簪。",
        ),
        (
            "M03_俯身猛撕_中近景连续跟拍起幅",
            [n_lin, n_box, n_hall, n_hero],
            f"{STYLE} 侧上方俯拍中近景，场景延续{E}。画面左侧穿玄黑定制西装的年轻男子（严格仅采用{L}的外貌、发型与黑色西装，袖口严格为黑色西装）正俯身探向中央黑曜石验货台上的漆黑紫檀凶匣{B}，他戴古金机械腕表的左手五指已死死攥住凶匣顶部的暗金古篆纸封条发力欲撕，嘴角带着狂妄嗤笑；画面右侧远景虚化处隐约可见暗绛红长裙女性身影（对应{H}）冷眼旁观；暖金顶灯照亮封条纹理。",
        ),
        (
            "M04_炮弹击飞_低机位多人爆发",
            [n_lin, n_box, n_hall],
            f"{STYLE} 低机位超广角动态强冲击画面，场景延续{E}。右侧黑曜石台上已掀开的紫檀凶匣{B}内轰然喷涌出一条狰狞狂暴的墨黑猩红怨煞黑龙浓雾，如炮弹般直线扑向画面左侧；左侧穿玄黑西装的林少（仅采用{L}外貌与西装）被黑煞气浪狠狠掀离地面向大理石柱倒飞摔去、满脸骇然；后景两名黑衣保镖同时被冲击波掀翻；顶灯爆闪熄灭，后方巨幅暴雨落地窗玻璃炸出大片蛛网裂纹，强动态张力。",
        ),
        (
            "M05_濒死绝境_过山车谷底",
            [n_lin, n_hall],
            f"{STYLE} 极度压迫感的9:16纵向深度构图，场景为玻璃炸裂的暴雨夜暗黑密室{E}。画面中下方，狼狈跌退至裂纹落地窗墙角的年轻男子（仅采用{L}外貌与凌乱玄黑西装）背靠碎裂玻璃退无可退，惨白冷汗满面、丹凤眼极度圆睁惊恐仰视上方；画面正上方至前景压顶扑下一颗庞大狰狞的墨黑猩红怨煞黑龙巨首，猩红竖瞳凶光毕露、血盆獠牙大口距林少面门仅剩三寸，浓黑阴影吞没他半张脸，窒息绝望濒死感拉满！",
        ),
        (
            "M06_千钧亮瞳拔簪_救场前奏",
            [n_hero, n_hall],
            f"{STYLE} 胸上近景微仰高光特写，场景延续{E}。画面严格只有唯一女性角色（仅采用{H}外貌与暗绛红金绣长裙）：几缕狂暴猩红墨黑雾丝高速掠过她冷白脸颊，她的冷琥珀眼瞳深处轰然亮起璀璨旋转的熔金色太古玄门符纹；她唇角微勾极冷杀意，纤白右手稳稳捏住发间唯一一根白玉雕龙古金长簪正干脆利落向外抽出，玉簪已迸发耀眼暗金流光，乌黑长发迎风扬起。严禁头上残留第二根发簪。",
        ),
        (
            "M07_闪身护前秒杀_过山车爆顶",
            [n_hero, n_lin, n_box, n_hall],
            f"{STYLE} 18mm超广角极低机位纵深高潮同框，场景延续{E}。画面左下方前景为抱头瘫倒在碎玻璃大理石地上的玄黑西装林少背影（对应{L}）；画面中央核心，谢绛雪（严格仅采用{H}外貌、暗绛红高开叉金绣长裙与散开狂舞的及腰黑长直发）已闪身挡在林少身前，右手高执绽放耀眼金光的白玉雕龙簪果断凌空向下猛点；巨大的璀璨暗金太古八卦剑纹法阵自空中轰然压下，将咆哮挣扎的墨黑猩红黑龙硬生生摁回下方紫檀凶匣{B}中，金黑光影剧烈对冲！",
        ),
        (
            "M08_高跟压手求饶_俯拍压迫同框",
            [n_lin, n_hero, n_hall],
            f"{STYLE} 高角度俯拍纵深压迫构图，场景延续狼藉暗黑密室{E}。画面右侧前景严格仅露出膝下局部（对应{H}的暗绛红金绣高开叉裙摆下摆与10cm黑金尖头细高跟），一只纤细黑金细高跟正威严踩定在画面中下大理石地面上，距离林少颤抖撑地的手背仅三寸、鞋底漾开一圈淡暗金灵纹（前景严禁出现女性上半身或第二张人脸！）；画面中左侧瘫跪在地的年轻男子（仅采用{L}外貌与凌乱黑西装）冷汗湿透碎发、红眼眶惨白绝望地仰望右上方苦苦哀求。",
        ),
        (
            "M09_过肩逼问劈屏_极低仰拍压迫",
            [n_hero, n_lin, n_hall],
            f"{STYLE} 极低角度过肩仰拍终极压迫构图，场景延续{E}。画面左下方前景为浅景深虚化的瘫跪男子仰头黑发后脑勺（对应{L}）；画面中上方核心被居高临下的唯一女性角色（严格仅采用{H}外貌、散开飘扬黑长直与暗绛红金绣丝绒长裙）彻底占据，身后飘散暗金余烬与窗外冷蓝闪电勾勒绝美逆光轮廓，她眼神冷冽充满杀意低睨下方，纤白右手在胸前横执流光未熄的白玉雕龙古金长簪蓄势欲劈，压迫感封神。",
        ),
    ]

    print(f"\n=== [3/3] 铺设 9 镜纵深同框首帧节点（未运行 / 0 积分 / model={args.model} {args.resolution}） ===")
    out_map = {
        "projectId": pid,
        "webUrl": f"https://jimeng.jianying.com/ai-tool/ai-canvas/{pid}",
        "assets": {
            "hero": n_hero, "villain": n_lin, "hall": n_hall, "casket": n_box,
            "voice_hero": n_v_hero, "voice_lin_cocky": n_v_lin1, "voice_lin_terrified": n_v_lin2,
        },
        "shots": {},
    }
    for idx, (title, refs, pr) in enumerate(shots):
        col = idx % 5
        row = idx // 5
        x = col * 460
        y = 920 + row * 620
        nid = create_shot_node(pid, existing, title, args.model, args.resolution, refs, pr, x, y)
        out_map["shots"][title] = nid

    manifest = ROOT / "prompts" / "十亿开凶匣_v5_即梦画布节点清单.json"
    manifest.write_text(json.dumps(out_map, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[DONE] 画布全部铺设完成（0 积分消耗）！清单已保存: {manifest}")
    print(f"打开即梦画布直接免费抽卡: {out_map['webUrl']}")


if __name__ == "__main__":
    main()
