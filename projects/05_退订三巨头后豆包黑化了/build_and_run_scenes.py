#!/usr/bin/env python3
"""
一键创建「05_退订三巨头后豆包黑化了 · 场景空镜(0°/90°/180°)与核心道具」即梦画布，
自动运行生成（先跑 0° 主空镜+序幕+闪回+3 道具，再连线 0° 锁场跑 180° 和 90°），
并全部拉取到本地 assets/scenes/ 与 assets/props/。
"""
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parent
STATE_PATH = BASE / "scene_canvas_state.json"
SCENES_DIR = BASE / "assets" / "scenes"
PROPS_DIR = BASE / "assets" / "props"
SCENES_DIR.mkdir(parents=True, exist_ok=True)
PROPS_DIR.mkdir(parents=True, exist_ok=True)

CANVAS_NAME = "05_退订三巨头后豆包黑化了_场景空镜与道具"

STYLE_PREFIX_SCENE = (
    "顶级唯美3D国漫番剧电影级场景渲染空镜（类似《吞噬星空》《仙逆》顶流3D国漫现代都市高精度场景质感），"
    "细腻真实的材质光影与柔和空气透视，完全静止的纯净无人空景。"
)

STAGE1_NODES = [
    {
        "key": "office_0",
        "title": "空镜_CEO办公室_0度主景",
        "ratio": "16:9",
        "x": 0,
        "y": 0,
        "out": SCENES_DIR / "scene_ceo_office_0deg.png",
        "prompt": (
            f"{STYLE_PREFIX_SCENE}横屏16:9，平视人眼机位（约1.5米），0度正面望向现代豪华CBD写字楼顶层CEO专属办公室纵深："
            "宽阔通透的顶层空间，正前方与左侧为宏伟的270度全景落地玻璃窗，窗外是晴朗蓝天下的繁华现代大都市CBD摩天大楼天际线；"
            "明亮温暖的上午日光从画面左侧全景落地窗向右斜射入室，在深灰纹理抛光大理石地面上投下清晰柔和的斜长窗格光斑。"
            "画面中景正中央端正摆放一张宽大沉稳的深黑曜石配胡桃木纹总裁大办公桌与黑色真皮高背总裁椅，桌面整洁宽阔，办公桌右侧边缘整齐放着一只极简黑色亚克力卡槽；"
            "办公桌左前方地面靠桌侧摆放一只极简哑光黑金属垃圾桶；画面右侧靠近落地窗区域摆放一组现代浅灰真皮会客沙发与黑色大理石矮茶几。"
            "整体构图开阔高级、冷暖对比清晰，画面中无任何人物，纯净无人空景。"
        ),
    },
    {
        "key": "rooftop_rain",
        "title": "空镜_序幕暴雨天台_冷蓝夜景",
        "ratio": "16:9",
        "x": 0,
        "y": 560,
        "out": SCENES_DIR / "scene_rooftop_rain_night.png",
        "prompt": (
            f"{STYLE_PREFIX_SCENE}横屏16:9，平视微仰机位，冷蓝暴雨夜现代大都市CBD摩天大楼顶层露天观景天台："
            "前景为被倾盆暴雨淋得湿润反光的深灰色石板天台地面，中景横贯一排现代极简透明钢化玻璃护栏（玻璃表面挂满密集雨珠）；"
            "护栏之外是令人窒息的庞大现代都市CBD摩天大楼群夜景，整座城市的万家灯火几乎全部熄灭陷入死寂，唯有零星几块巨型楼体广告屏闪烁着刺眼的暗红故障警报光；"
            "深蓝灰厚重乌云低垂，漫天斜织的细密冷蓝雨丝在冷蓝月光与微弱暗红警报反光中清晰可见。冷蓝与暗红极强戏剧氛围，画面中无任何人物，纯净无人空景。"
        ),
    },
    {
        "key": "city_apocalypse",
        "title": "空镜_闪回灭世街头_烈焰猩红",
        "ratio": "16:9",
        "x": 0,
        "y": 1120,
        "out": SCENES_DIR / "scene_city_apocalypse_red.png",
        "prompt": (
            f"{STYLE_PREFIX_SCENE}横屏16:9，低机位微仰大广角，高饱和烈焰猩红色调的现代大都市CBD宽阔主干道街头灾难空镜："
            "两侧高耸入云的玻璃幕墙摩天大楼外立面巨型电子屏全线爆发刺眼猩红故障光晕，天空被翻涌的暗红风暴云与飘散的红黑火星余烬笼罩；"
            "宽阔柏油马路布满细密龟裂痕迹，远处几辆现代轿车杂乱停滞熄火，空气中弥漫浓烈猩红雾气与强烈逆光丁达尔光束，充满末日崩塌的史诗级压迫感。"
            "画面中无任何人物，纯净无人空景。"
        ),
    },
    {
        "key": "prop_stamp",
        "title": "道具_大红印章_删",
        "ratio": "1:1",
        "x": 0,
        "y": 1680,
        "out": PROPS_DIR / "prop_stamp_delete.png",
        "prompt": (
            "顶流唯美3D国漫番剧精绘立体光影商业产品棚拍静物道具设定图。画幅1:1，纯平一体浅中性纯灰无缝影棚背景，顶部与侧前方柔和柔光箱均匀布光，底部克制柔和接触阴影。"
            "画面正中央孤立摆放单个高质感现代办公红木配暗红烤漆长方体印章，印章微倾展示正面与印面，采用温润漆面与精致金属包边材质；"
            "印章正面醒目清晰地印制超大号端正锐利的红色汉字“删”（笔画完整准确、一眼可读）。整件道具完整居中、四周留足纯灰留白，全局锐利合焦。"
        ),
    },
    {
        "key": "prop_card",
        "title": "道具_企业订阅黑卡_20美元",
        "ratio": "4:3",
        "x": 560,
        "y": 1680,
        "out": PROPS_DIR / "prop_black_card_20.png",
        "prompt": (
            "顶流唯美3D国漫番剧精绘立体光影商业产品棚拍静物道具设定图。画幅4:3，纯平一体浅中性纯灰无缝影棚背景，顶部与侧前方柔和柔光箱均匀布光，底部克制柔和接触阴影。"
            "画面正中央孤立平放单张轻薄高级的哑光曜石黑硬质塑料企业VIP订阅黑卡，卡面带极细腻微拉丝暗金几何边纹与芯片细节；"
            "黑卡正中央醒目清晰地印制超大号端正锐利的烫金字符“$20”（字迹锐利准确无乱码、一眼可读）。整件道具完整居中、四周留足纯灰留白，全局锐利合焦。"
        ),
    },
    {
        "key": "prop_cooler",
        "title": "道具_无线银色静音散热底座",
        "ratio": "4:3",
        "x": 1120,
        "y": 1680,
        "out": PROPS_DIR / "prop_wireless_cooler.png",
        "prompt": (
            "顶流唯美3D国漫番剧精绘立体光影商业产品棚拍静物道具设定图。画幅4:3，纯平一体浅中性纯灰无缝影棚背景，顶部与侧前方柔和柔光箱均匀布光，底部克制柔和接触阴影。"
            "画面正中央孤立摆放一台极简高奢的无线超薄拉丝航空银色铝合金静音散热底座（完全无线设计、机身四周无任何电源线或USB线缆），"
            "机身呈精致微倾流线型几何切面，顶部有细腻精密金属散热微孔阵列，底座边缘镶嵌一圈极克制的微弱冰蓝色呼吸灯带，充满未来感轻奢科技美学。"
            "整件道具完整居中、四周留足纯灰留白，全局锐利合焦。"
        ),
    },
]


def find_cli():
    exe = shutil.which("dreamina-canvas")
    if exe:
        return exe
    cand = Path.home() / "bin" / "dreamina-canvas.exe"
    if cand.exists():
        return str(cand)
    sys.exit("出错：找不到 dreamina-canvas.exe")


CLI = find_cli()


def run_cli(args, retries=3):
    last = ""
    for i in range(1, retries + 1):
        p = subprocess.run([CLI, "--non-interactive", "--yes", "--format", "json"] + args,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode == 0:
            try:
                data = json.loads(p.stdout)
                if data.get("ok"):
                    return data
            except ValueError:
                pass
        last = f"dreamina-canvas {' '.join(args[:3])} 失败:\n{p.stdout}\n{p.stderr}"
        if i < retries:
            time.sleep(2)
    raise RuntimeError(last)


def pick(d, *paths):
    for path in paths:
        cur = d
        for k in path.split("."):
            cur = cur.get(k) if isinstance(cur, dict) else None
        if cur:
            return cur
    return None


def create_run_download(pid, spec, existing, ref_node_id=None):
    title = spec["title"]
    if title in existing:
        nid = existing[title]
        info = run_cli(["node", "show", "--project-id", pid, "--node-id", nid])
        node = info["data"]["nodes"][0]["node"]
        if node.get("status") != "success":
            print(f"  [运行已有草稿] {title} ({nid})...")
            run_cli(["node", "run", "--project-id", pid, "--node-id", nid,
                     "--wait", "--credit-ceiling", "8", "--timeout", "6m"])
            info = run_cli(["node", "show", "--project-id", pid, "--node-id", nid])
            node = info["data"]["nodes"][0]["node"]
        else:
            print(f"  [复用已完成] {title} ({nid})")
    else:
        mode = "i2i" if ref_node_id else "t2i"
        prompt = spec["prompt"].replace("{{node:REF}}", f"{{{{node:{ref_node_id}}}}}") if ref_node_id else spec["prompt"]
        args = [
            "node", "create", "image",
            "--project-id", pid,
            "--title", title,
            "--mode", mode,
            "--model", "seedream_5.5",
            "--ratio", spec["ratio"],
            "--resolution", "1.5K",
            "--count", "1",
            "--x", str(spec["x"]),
            "--y", str(spec["y"]),
            "--run", "--wait",
            "--credit-ceiling", "8",
            "--timeout", "6m",
        ]
        if ref_node_id:
            args += ["--ref", f"node:{ref_node_id}"]
        args += ["--prompt", prompt]
        print(f"  [新建并生成] {title}...")
        r = run_cli(args)
        nid = pick(r, "data.node.nodeId", "data.nodeId")
        info = run_cli(["node", "show", "--project-id", pid, "--node-id", nid])
        node = info["data"]["nodes"][0]["node"]

    rid = node.get("currentResourceId")
    if not rid:
        raise RuntimeError(f"{title} 生成完成但无 currentResourceId")
    out_path = spec["out"]
    run_cli(["resource", "download", rid, "--project-id", pid, "-o", str(out_path)])
    print(f"  [已拉取] {out_path.name} ({out_path.stat().st_size:,} bytes)")
    return spec["key"], nid


def main():
    state = json.loads(STATE_PATH.read_text(encoding="utf-8-sig")) if STATE_PATH.exists() else {}
    if state.get("canvas_name") != CANVAS_NAME:
        state = {"canvas_name": CANVAS_NAME}

    def save():
        STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    if not state.get("created"):
        state.setdefault("projectId", str(uuid.uuid4()))
        save()
        r = run_cli(["canvas", "create", CANVAS_NAME, "--project-id", state["projectId"]])
        state["projectId"] = pick(r, "data.project.projectId", "data.projectId") or state["projectId"]
        state["webUrl"] = pick(r, "data.project.webUrl") or f"https://jimeng.jianying.com/ai-tool/ai-canvas/{state['projectId']}"
        state["created"] = True
        save()

    pid = state["projectId"]
    print(f"画布：{CANVAS_NAME} -> {state['webUrl']}")

    ls = run_cli(["node", "ls", "--project-id", pid, "--limit", "50"])
    existing = {it["title"]: it["nodeId"] for it in ls["data"]["items"] if it.get("title")}
    nodes = state.setdefault("nodes", {})

    print("\n=== Stage 1: 并行生成 0° 主空镜 + 序幕/闪回空镜 + 3 道具 ===")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(create_run_download, pid, sp, existing, None) for sp in STAGE1_NODES]
        for fut in concurrent.futures.as_completed(futs):
            k, nid = fut.result()
            nodes[k] = nid
            save()

    ref_0 = nodes["office_0"]
    stage2_nodes = [
        {
            "key": "office_180",
            "title": "空镜_CEO办公室_180度反向",
            "ratio": "16:9",
            "x": 560,
            "y": 0,
            "out": SCENES_DIR / "scene_ceo_office_180deg.png",
            "prompt": (
                "仅参考输入图{{node:REF}}的顶流唯美3D国漫番剧画风、深灰抛光大理石地面材质、胡桃木与黑曜石装饰风格与晴朗上午日光色温，"
                "将摄影机原地水平旋转180度，完全背对原全景落地窗（画面中无落地窗与窗外大楼）。"
                "光线与输入图严格180度左右镜像：明亮温暖的上午日光从画面右侧斜射入室，在大理石地面投下向右前方延伸的柔和光影。"
                "画面正前方纵深清晰呈现厚重的深色金属边框双开透明/半磨砂玻璃总裁办公室大门（门外隐约可见明亮宽敞的现代科技公司开放办公区）；"
                "左侧墙面为极具设计感的深胡桃木顶天立地现代书墙与陈列柜，右侧前景隐约可见浅灰真皮会客沙发一角。"
                "横屏16:9，平视人眼机位（约1.5米），完全静止的纯净无人空景。"
            ),
        },
        {
            "key": "office_90",
            "title": "空镜_CEO办公室_90度侧向",
            "ratio": "16:9",
            "x": 1120,
            "y": 0,
            "out": SCENES_DIR / "scene_ceo_office_90deg.png",
            "prompt": (
                "仅参考输入图{{node:REF}}的顶流唯美3D国漫番剧画风、深灰抛光大理石地面材质、胡桃木与黑曜石总裁桌造型、浅灰真皮沙发与晴朗上午日光色温，"
                "将摄影机水平旋转90度，从侧面横拍宽敞的CBD顶层CEO办公室纵深。"
                "画面左侧为高耸通透的全景落地玻璃窗与晴朗CBD摩天大楼天际线，明亮上午日光从画面左侧向右斜射入室，在深灰大理石地面投下清晰斜长光斑；"
                "画面中央横向摆放那张宽大的黑曜石配胡桃木纹总裁大办公桌与高背黑皮总裁椅，桌旁地面清晰摆放那只极简哑光黑金属垃圾桶；"
                "画面右侧纵深延伸至深色胡桃木书墙与双开玻璃办公室大门方向。"
                "横屏16:9，平视人眼机位（约1.5米），完全静止的纯净无人空景。"
            ),
        },
    ]

    print("\n=== Stage 2: 连线 0° 主空镜锁场生成 180° 与 90° 衍生空镜 ===")
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        futs = [ex.submit(create_run_download, pid, sp, existing, ref_0) for sp in stage2_nodes]
        for fut in concurrent.futures.as_completed(futs):
            k, nid = fut.result()
            nodes[k] = nid
            save()

    print("\n全部 5 张场景空镜 + 3 张核心道具已生成并拉取到本地！")
    print(f"画布链接：{state['webUrl']}")


if __name__ == "__main__":
    main()
