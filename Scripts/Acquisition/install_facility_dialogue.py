"""Install the approved facility portraits, bubble and character dialogue."""
from pathlib import Path
import json
import shutil
import struct

import unreal as u


PROJECT = Path(u.Paths.project_dir()).resolve()
OUT = PROJECT / "Saved/FacilityDialogue_20261125"
PORTRAITS = PROJECT / "ArtSource/Production/20261125/NPC_Dialogue_Portraits_Approved"
BUBBLE = PROJECT / "ArtSource/UI/Production/20261125/DialogueBubble_Clean/DialogueBubble.png"
ART = "/Game/Game/UI/Art/Dialogue"
FACILITIES = "/Game/Game/Maps/Facilities"
ASSETS = u.EditorAssetLibrary
BLUEPRINTS = u.BlueprintEditorLibrary

CONTENT = {
    "Fox": {
        "name": "로완", "kind": "shop", "portrait": "FoxMerchant",
        "portrait_source": PROJECT / "ArtSource/Production/20261127/Rowan_Portrait_Eyes/FoxMerchant_Portrait_Rev01.png",
        "intro": [
            ("어서 와요. 등불 옆으로 오면 물건이 잘 보일 거예요.",),
            ("먼 길을 걸어오셨나 봐요.", "다음 길에 요긴할 만한 걸 좀 모아 뒀어요."),
            ("발소리가 들려서 등불을 켰어요.", "여기 있는 건 제가 돌아다니며 하나씩 모은 물건이에요.", "뭐가 쓸 만한지 천천히 살펴봐요."),
            ("오늘은 길이 제법 험했죠?", "저도 오는 길에 배낭을 몇 번이나 고쳐 멨어요."),
        ],
        "service": {
            "열기": [
                "마음에 드는 게 있으면 집어 보세요.",
                "다음 방에 가져갈 물건을 골라 봐요.",
                "진열한 물건부터 천천히 둘러보세요.",
                "이번엔 가벼운 물건도 좀 챙겨 왔어요.",
            ],
            "구매성공": ["잘 골랐어요. 길에서 요긴할 거예요.", "고마워요. 조심히 가져가세요.", "마음에 드셨다니 다행이에요."],
            "리롤성공": ["배낭 안쪽에 있던 것도 꺼내 봤어요.", "자, 이번엔 이쪽 물건들을 봐요.", "다른 물건으로 바꿔 놓았어요."],
        },
    },
    "Lake": {
        "name": "엘린", "kind": "evolution", "portrait": "LadyOfTheLake",
        "intro": [
            ("어서 오세요. 물가에선 조금 천천히 걸어도 괜찮아요.",),
            ("물결이 잦아들었네요.", "그 무기를 가까이 가져와 볼래요?"),
            ("여기까지 오느라 수고했어요.", "당신이 지닌 무기에도 지나온 길의 흔적이 남아 있어요.", "호수에 비춰 보면 그다음 모습이 보일지도 몰라요."),
            ("호수가 오늘은 유난히 맑아요.", "무기에 어떤 길이 열려 있는지 함께 살펴봐요."),
        ],
        "service": {
            "열기": [
                "지금 무기에 이어지는 길을 살펴봐요.",
                "열린 가능성이 있다면 여기서 볼 수 있어요.",
                "무기가 어떤 모습으로 달라지는지 확인해 보세요.",
                "천천히 들여다보고 마음에 드는 길을 골라요.",
            ],
            "진화성공": ["무기에 새로운 힘이 깃들었어요.", "이제 조금 다른 물결이 느껴지네요.", "달라진 무기를 잘 써 주세요."],
        },
        "weapon_greetings": {
            "WelcomeSealedCaliburn": [
                "그 검의 봉인을 한 겹 걷어낼게요.",
                "칼리번에 남은 봉인을 호수에 비춰 봐요.",
                "봉인 너머의 힘이 느껴져요. 함께 살펴볼까요?",
            ],
            "WelcomeCaliburn": [
                "기사왕의 검에 잠든 마지막 힘을 깨울게요.",
                "검이 달라졌네요. 아직 남은 힘을 살펴봐요.",
                "칼리번에 남은 마지막 흔적을 호수에 비춰 보세요.",
            ],
        },
    },
    "Stag": {
        "name": "알반", "kind": "shrine", "portrait": "ShrineStag",
        "intro": [
            ("머물러 쉬게나. 짐을 내려놓으렴.",),
            ("먼 걸음에 지쳤겠구나.", "여기서는 잠깐 숨을 고르고 가도 좋단다."),
            ("고요한 곳까지 잘 찾아왔구나.", "여기서는 급히 다음 걸음을 내디딜 필요가 없단다.", "지금 네게 필요한 것이 무엇인지 생각해 보렴."),
            ("발걸음에 여정의 무게가 실려 있구나.", "지금은 그 무게를 조금 덜어도 괜찮단다."),
        ],
        "service": {
            "열기": [
                "몸을 돌볼지, 짐을 덜어낼지 천천히 정하렴.",
                "지금 네게 필요한 것을 살펴보렴.",
                "여기서는 마음을 가라앉히고 골라도 좋단다.",
                "쉬어 갈 자리는 있으니 서두르지 말거라.",
            ],
            "회복성공": ["숨이 한결 고르게 돌아왔구나.", "이제 다시 걸을 힘이 생겼겠구나.", "아픈 곳이 가라앉았으면 좋겠구나."],
            "제거성공": ["내려놓은 것은 이곳에 두고 가거라.", "짐이 가벼워졌으니 걸음도 나아지겠구나.", "비워 둔 자리는 앞으로 네가 채우면 된단다."],
            "선물성공": ["남은 길에 보태거라.", "작은 것이라도 다음 걸음에 보탬이 되길.", "가져가렴. 먼 길에 쓸 일이 있을 게다."],
        },
    },
}


def backup(asset):
    package = asset.get_path_name().split(".", 1)[0]
    relative = Path("Content") / (package.removeprefix("/Game/") + ".uasset")
    source = PROJECT / relative
    target = OUT / "Backup" / relative
    if source.exists() and not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def save(asset):
    assert ASSETS.save_loaded_asset(asset, False), asset.get_path_name()


def texture(source, name, size):
    assert struct.unpack(">II", source.read_bytes()[16:24]) == size, source
    path = f"{ART}/{name}"
    if ASSETS.does_asset_exist(path):
        backup(u.load_asset(path))
    task = u.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = str(source), ART, name
    task.automated, task.replace_existing, task.save = True, True, False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    assert path + "." + name in task.imported_object_paths, list(task.imported_object_paths)
    asset = u.load_asset(path)
    assert isinstance(asset, u.Texture2D), path
    asset.set_editor_properties({
        "filter": u.TextureFilter.TF_NEAREST,
        "mip_gen_settings": u.TextureMipGenSettings.TMGS_NO_MIPMAPS,
        "lod_group": u.TextureGroup.TEXTUREGROUP_UI,
        "compression_settings": u.TextureCompressionSettings.TC_EDITOR_ICON,
        "srgb": True,
    })
    save(asset)
    return asset


def dialogue_rule(index, event, lines):
    rule = u.ARDialogueRule()
    rule.set_editor_properties({"id": f"FacilityDialogue25_{index}", "event": event, "priority": 1, "lines": lines})
    return rule


def existing_rules(dialogue, spec):
    for rule in dialogue.get_editor_property("rules"):
        name = str(rule.get_editor_property("id"))
        if name.startswith("FacilityDialogue25_"):
            continue
        if str(rule.get_editor_property("event")) == "열기":
            if name == "FacilityWelcome":
                continue
            if lines := spec.get("weapon_greetings", {}).get(name):
                rule.set_editor_property("lines", lines)
        yield rule


def install():
    OUT.mkdir(parents=True, exist_ok=True)
    style = u.load_asset("/Game/Game/UI/Styles/DA_RunUIStyle")
    images = dict(style.get_editor_property("images"))
    originals = images.copy()
    images[u.Name("npc.dialogue.box")] = texture(BUBBLE, "T_DialogueBox_Approved", (192, 45))
    evidence = {}
    for short, spec in CONTENT.items():
        assert {len(sequence) for sequence in spec["intro"]} == {1, 2, 3}
        portrait = spec["portrait"]
        source = spec.get("portrait_source", PORTRAITS / f"{portrait}_Portrait.png")
        image = texture(source, f"T_DialoguePortrait_{portrait}", (288, 312))
        images[u.Name(f'npc.dialogue.{spec["kind"]}')] = image
        rules = [dialogue_rule(0, "첫인사", ["\n".join(lines) for lines in spec["intro"]])]
        rules += [dialogue_rule(i, event, lines) for i, (event, lines) in enumerate(spec["service"].items(), 1)]
        bps = []
        for suffix in ("Facility", "RoomFacility"):
            bp = u.load_asset(f"{FACILITIES}/BP_{short}{suffix}")
            backup(bp)
            cdo = u.get_default_object(BLUEPRINTS.generated_class(bp))
            services, dialogue = (cdo.get_editor_property(name) for name in ("Services", "Dialogue"))
            assert services.get_outer() == cdo and dialogue.get_outer() == cdo, bp.get_name()
            for obj in (bp, cdo, services, dialogue):
                obj.modify()
            services.set_editor_properties({"speaker": spec["name"], "portrait": image})
            previous = list(existing_rules(dialogue, spec))
            dialogue.set_editor_property("rules", previous + rules)
            save(bp)
            bps.append(bp.get_name())
        evidence[spec["name"]] = {"blueprints": bps, "portrait": image.get_path_name(),
                                  "intro_lengths": [len(lines) for lines in spec["intro"]],
                                  "service_candidates": {event: len(lines) for event, lines in spec["service"].items()}}
    if images != originals:
        backup(style)
        style.set_editor_property("images", images)
        save(style)
    (OUT / "Applied.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    install()
