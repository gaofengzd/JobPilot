"""Build a frozen blind-annotation packet and score only reviewed human labels."""

import argparse
import csv
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import correlation, mean

from app.business.education import compare_education
from app.business.matching_engine import EvidenceMatchingEngine, MatchingEngine
from app.business.workbench import compare_conditions
from app.schemas.candidate import CandidateProfile
from app.schemas.job import JobProfile
from app.schemas.workbench import Preferences
from app.services.embedding import BGEEmbeddingClient
from app.utils.resume_files import ResumeDocument

ROOT = Path(__file__).resolve().parents[1]
VERSION = "blind-ranking-2026.1"
DATASET = ROOT / "eval/datasets/blind_ranking_v1.json"
PACKET = ROOT / "eval/annotations/blind_v1"
FIELDS = [
    "case_id",
    "resume_id",
    "job_id",
    "resume_text",
    "job_text",
    "relevance_0_to_3",
    "rank_1_best_to_3",
    "hard_conflict_yes_no_unclear",
    "insufficient_info_yes_no",
    "rationale",
]
REVIEW_FIELDS = [
    "case_id",
    "job_id",
    "a_relevance",
    "b_relevance",
    "a_rank",
    "b_rank",
    "a_hard_conflict",
    "b_hard_conflict",
    "a_insufficient_info",
    "b_insufficient_info",
    "final_relevance",
    "final_rank",
    "final_hard_conflict",
    "final_insufficient_info",
    "reviewer_ref",
    "reviewed_at",
    "resolution_note",
]
SCENARIOS = [
    "standard",
    "city_conflict",
    "info_insufficient",
    "days_conflict",
    "education_conflict",
    "standard",
    "months_conflict",
    "start_conflict",
    "info_insufficient",
    "standard",
]
PROFESSIONS = {
    "后端开发": {
        "code": "backend",
        "title": "后端开发实习生",
        "alternates": ("Kafka", "Kubernetes", "微服务治理"),
        "resumes": [
            (
                "上海",
                4,
                3,
                "2027-03-01",
                ("Python", "FastAPI", "Redis"),
                "订单查询服务",
                "使用 Python 和 FastAPI 开发订单查询接口，并用 Redis 缓存热点订单。",
            ),
            (
                "杭州",
                5,
                4,
                "2027-02-15",
                ("Java", "Spring", "MySQL"),
                "库存管理系统",
                "使用 Java 和 Spring 开发库存接口，用 MySQL 保存库存记录。",
            ),
            (
                "北京",
                3,
                6,
                "2027-01-15",
                ("Python", "Django", "PostgreSQL"),
                "内容管理平台",
                "使用 Python 和 Django 实现内容管理，用 PostgreSQL 维护文章数据。",
            ),
            (
                "深圳",
                4,
                3,
                "2027-03-15",
                ("Go", "Gin", "Docker"),
                "服务部署工具",
                "使用 Go 和 Gin 编写服务接口，并用 Docker 部署开发环境。",
            ),
            (
                "上海",
                4,
                6,
                "2027-02-01",
                ("Python", "FastAPI", "Docker"),
                "任务调度服务",
                "使用 Python 和 FastAPI 开发任务调度接口，用 Docker 运行服务。",
            ),
        ],
    },
    "前端开发": {
        "code": "frontend",
        "title": "前端开发实习生",
        "alternates": ("Angular", "Webpack", "小程序"),
        "resumes": [
            (
                "上海",
                4,
                3,
                "2027-03-01",
                ("Vue", "TypeScript", "Vite"),
                "电商管理后台",
                "使用 Vue 和 TypeScript 编写商品管理页面，并用 Vite 构建项目。",
            ),
            (
                "杭州",
                5,
                4,
                "2027-02-15",
                ("React", "TypeScript", "CSS"),
                "数据看板",
                "使用 React 和 TypeScript 开发数据看板，用 CSS 完成响应式布局。",
            ),
            (
                "北京",
                3,
                6,
                "2027-01-15",
                ("Vue", "JavaScript", "Element Plus"),
                "表单配置系统",
                "使用 Vue 和 JavaScript 实现表单配置，用 Element Plus 组织页面组件。",
            ),
            (
                "深圳",
                4,
                3,
                "2027-03-15",
                ("React", "Next.js", "Node.js"),
                "内容展示站点",
                "使用 React 和 Next.js 开发内容页面，用 Node.js 提供页面数据。",
            ),
            (
                "上海",
                4,
                6,
                "2027-02-01",
                ("Vue", "TypeScript", "ECharts"),
                "可视化工作台",
                "使用 Vue 和 TypeScript 开发可视化工作台，用 ECharts 展示指标。",
            ),
        ],
    },
    "数据分析": {
        "code": "data",
        "title": "数据分析实习生",
        "alternates": ("Spark", "Hive", "流式计算"),
        "resumes": [
            (
                "上海",
                4,
                3,
                "2027-03-01",
                ("Python", "SQL", "Pandas"),
                "销售分析",
                "使用 Python 和 SQL 提取销售数据，并用 Pandas 分析销售趋势。",
            ),
            (
                "杭州",
                5,
                4,
                "2027-02-15",
                ("Python", "SQL", "scikit-learn"),
                "流失预测",
                "使用 Python 和 SQL 整理用户样本，并用 scikit-learn 建立流失预测模型。",
            ),
            (
                "北京",
                3,
                6,
                "2027-01-15",
                ("SQL", "Excel", "Tableau"),
                "经营报表",
                "使用 SQL 汇总经营数据，并用 Excel 和 Tableau 制作经营报表。",
            ),
            (
                "深圳",
                4,
                3,
                "2027-03-15",
                ("Python", "Pandas", "NumPy"),
                "实验效果分析",
                "使用 Python 和 Pandas 清理实验数据，并用 NumPy 计算实验指标。",
            ),
            (
                "上海",
                4,
                6,
                "2027-02-01",
                ("SQL", "Python", "Power BI"),
                "供应链仪表盘",
                "使用 SQL 和 Python 整理供应链数据，并用 Power BI 展示交付指标。",
            ),
        ],
    },
}


def digest_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def dataset_bytes(data: dict) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def resume_text(skills, project_name, description, city, days, months, available):
    return (
        "教育经历\n合成大学 本科 在读\n"
        f"专业技能：{'、'.join(skills)}\n"
        f"项目经历\n{project_name}：{description}\n"
        f"求职条件：{city}；每周可到岗 {days} 天；可连续实习 {months} 个月；"
        f"最早 {available} 到岗。"
    )


def build_job(title, duty, required, preferred, city, days, months, deadline, degree, index):
    requirement = "、".join(required) if required else "具体技能面议"
    text = (
        f"{title}\n岗位职责：{duty}\n任职要求：{requirement}。"
        + (f"加分技能：{'、'.join(preferred)}。" if preferred else "")
        + f"\n工作地点：{city}\n每周至少{days}天\n实习至少{months}个月"
        + f"\n最晚到岗：{deadline}\n学历要求：{degree}"
    )
    return {
        "text": text,
        "profile": {
            "job_index": index,
            "title": title,
            "required_skills": required,
            "preferred_skills": preferred,
            "responsibilities": [duty] if duty else [],
            "education_requirement": degree,
        },
    }


def build_dataset() -> dict:
    cases = []
    families = []
    case_number = 0
    for profession, config in PROFESSIONS.items():
        for family_index, values in enumerate(config["resumes"], 1):
            city, days, months, available, skills, project_name, description = values
            family_id = f"{config['code']}-source-{family_index}"
            resume_id = f"R{len(families) + 1:03d}"
            split = "dev" if family_index <= 3 else "holdout"
            candidate = {
                "education": [{"school": "合成大学", "degree": "本科", "end_date": "在读"}],
                "skills": list(skills),
                "projects": [
                    {
                        "name": project_name,
                        "description": description,
                        "technologies": list(skills),
                        "achievements": [],
                    }
                ],
                "experiences": [],
            }
            family_cases = []
            for repetition in range(2):
                case_number += 1
                group_index = (family_index - 1) * 2 + repetition
                scenario = SCENARIOS[group_index]
                other_city = {"上海": "北京", "北京": "上海", "杭州": "上海", "深圳": "北京"}[city]
                deadline = (date.fromisoformat(available) + timedelta(days=31)).isoformat()
                common = {
                    "title": config["title"],
                    "city": city,
                    "days": days,
                    "months": months,
                    "deadline": deadline,
                    "degree": "本科及以上",
                }
                primary, secondary, tertiary = skills
                alternate_a, alternate_b, other_duty = config["alternates"]
                jobs = [
                    build_job(
                        duty=description,
                        required=[primary, secondary],
                        preferred=[tertiary],
                        index=0,
                        **common,
                    ),
                    build_job(
                        duty=f"参与{other_duty}相关项目并协作完成数据与功能交付。",
                        required=[primary, alternate_a],
                        preferred=[secondary],
                        index=1,
                        **common,
                    ),
                    build_job(
                        duty=f"参与{other_duty}方向的开发与维护。",
                        required=[alternate_a, alternate_b],
                        preferred=[tertiary],
                        index=2,
                        **common,
                    ),
                ]
                if scenario == "city_conflict":
                    replacement = build_job(
                        **{**common, "city": other_city},
                        duty=description,
                        required=[primary, secondary],
                        preferred=[tertiary],
                        index=0,
                    )
                    jobs[0] = replacement
                elif scenario == "days_conflict":
                    jobs[0] = build_job(
                        **{**common, "days": min(7, days + 1)},
                        duty=description,
                        required=[primary, secondary],
                        preferred=[tertiary],
                        index=0,
                    )
                elif scenario == "months_conflict":
                    jobs[0] = build_job(
                        **{**common, "months": months + 3},
                        duty=description,
                        required=[primary, secondary],
                        preferred=[tertiary],
                        index=0,
                    )
                elif scenario == "start_conflict":
                    jobs[0] = build_job(
                        **{
                            **common,
                            "deadline": (
                                date.fromisoformat(available) - timedelta(days=1)
                            ).isoformat(),
                        },
                        duty=description,
                        required=[primary, secondary],
                        preferred=[tertiary],
                        index=0,
                    )
                elif scenario == "education_conflict":
                    jobs[0] = build_job(
                        **{**common, "degree": "硕士及以上"},
                        duty=description,
                        required=[primary, secondary],
                        preferred=[tertiary],
                        index=0,
                    )
                elif scenario == "info_insufficient":
                    jobs[1] = {
                        "text": (
                            f"{config['title']}\n"
                            "岗位职责：参与相关项目，具体技术方向、出勤与到岗安排面议。\n"
                            "任职要求：沟通能力良好。"
                        ),
                        "profile": {
                            "job_index": 1,
                            "title": config["title"],
                            "required_skills": [],
                            "preferred_skills": [],
                            "responsibilities": [],
                            "education_requirement": None,
                        },
                    }
                case_id = f"case-{case_number:03d}"
                for slot, job in enumerate(jobs, 1):
                    job.update(
                        {
                            "job_id": f"J{case_number:03d}-{slot}",
                            "scenario": scenario
                            if slot == (2 if scenario == "info_insufficient" else 1)
                            else "comparison",
                        }
                    )
                family_cases.append(case_id)
                cases.append(
                    {
                        "case_id": case_id,
                        "profession": profession,
                        "resume_family_id": family_id,
                        "resume_id": resume_id,
                        "split": split,
                        "resume_text": resume_text(
                            skills, project_name, description, city, days, months, available
                        ),
                        "candidate": candidate,
                        "preferences": {
                            "city": city,
                            "days_per_week": days,
                            "months": months,
                            "available_from": available,
                        },
                        "jobs": jobs,
                    }
                )
            families.append(
                {
                    "resume_family_id": family_id,
                    "resume_id": resume_id,
                    "profession": profession,
                    "split": split,
                    "case_ids": family_cases,
                }
            )
    return {
        "version": VERSION,
        "source": "Synthetic, source-isolated fixtures for two independent human annotators",
        "contains_human_labels": False,
        "families": families,
        "cases": cases,
    }


def guide_text() -> str:
    return f"""# {VERSION} 独立人工盲评说明

## 任务

两名标注者分别只打开自己名下的 CSV 和声明文件，不看对方文件、
数据集中的 scenario/split、系统分数或模型建议。
每组包含同一份合成简历与三个岗位。所有内容均为虚构评测输入，不是真实求职者资料。

- `relevance_0_to_3`：0=不适合，1=有限适配，2=基本适配，3=高度适配。根据简历与 JD 的证据判断。
- `rank_1_best_to_3`：每组唯一填写 1、2、3，1 为最适合；信息不足时仍给出最佳判断顺序并标记信息不足。
- `hard_conflict_yes_no_unclear`：城市、出勤、时长、到岗或学历有明确硬冲突填 yes；
  明确无冲突填 no；无法判断填 unclear。
- `insufficient_info_yes_no`：缺少影响适配判断的关键岗位信息时填 yes，否则填 no。
- `rationale`：有硬冲突、冲突不确定或信息不足时必填具体原文依据；其他行建议简述原因。

## 独立性与提交

1. 标注期间不讨论、不交换顺序、不查看系统评分，不调用 AI/模型生成、建议或修改标签。
2. 独立完成全部 90 行后，在对应 `annotator_*.json` 填写不同的 `person_ref`（可用代号）、完成时间。
   独立声明填 true、模型辅助填 false。真实身份映射由协调者另行保管。
3. 两人均提交后，协调者运行以下命令；若标签不完整，只生成待复核表，不计算人工指标。
   `uv run --locked --no-sync python -m eval.blind_eval --evaluate`
4. 对 `review.csv` 的每个分歧共同复核原文，填写最终相关性、顺序、硬冲突、信息不足，
   以及复核人、时间和理由。初次标注必须独立完成，复核可以讨论。
5. 再次运行上述命令。只有声明有效、180 份岗位标签完整、全部歧义复核完成时，
   才产生 `metrics.json` 和模型预测文件。

冻结数据集是 `eval/datasets/blind_ranking_v1.json`。调参集与保留集按完整简历来源隔离。
不得在查看保留集结果后回头修改标签。若需要修改输入或口径，应创建新版本，不覆盖本版本。
"""


def packet_rows(data: dict, annotator: str) -> list[dict]:
    rng = random.Random(731 if annotator == "a" else 947)
    cases = list(data["cases"])
    rng.shuffle(cases)
    rows = []
    for case in cases:
        jobs = list(case["jobs"])
        rng.shuffle(jobs)
        for job in jobs:
            rows.append(
                {
                    "case_id": case["case_id"],
                    "resume_id": case["resume_id"],
                    "job_id": job["job_id"],
                    "resume_text": case["resume_text"],
                    "job_text": job["text"],
                    "relevance_0_to_3": "",
                    "rank_1_best_to_3": "",
                    "hard_conflict_yes_no_unclear": "",
                    "insufficient_info_yes_no": "",
                    "rationale": "",
                }
            )
    return rows


def write_csv(path: Path, fields: list[str], rows: list[dict], *, bom: bool = False) -> None:
    with path.open("w", encoding="utf-8-sig" if bom else "utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def validate_packet(path: Path, expected: list[dict]) -> None:
    rows = read_csv(path) if path.is_file() else []
    actual_keys = [(row.get("case_id"), row.get("job_id")) for row in rows]
    expected_keys = [(row["case_id"], row["job_id"]) for row in expected]
    if rows and actual_keys != expected_keys:
        raise ValueError(f"Annotation packet was reordered or edited outside labels: {path}")


def generate(
    dataset_path: Path = DATASET, packet_dir: Path = PACKET, *, check: bool = False
) -> dict:
    data = build_dataset()
    raw = dataset_bytes(data)
    guide = guide_text()
    if check and not dataset_path.is_file():
        raise FileNotFoundError(dataset_path)
    dataset_path.parent.mkdir(parents=True, exist_ok=True)
    if dataset_path.exists() and dataset_path.read_bytes() != raw:
        raise ValueError("Frozen dataset differs; create a new version instead of overwriting it")
    packet_dir.mkdir(parents=True, exist_ok=True)
    guide_path = packet_dir / "annotation_guide.md"
    if check and not guide_path.is_file():
        raise FileNotFoundError(guide_path)
    if guide_path.exists() and guide_path.read_text(encoding="utf-8") != guide:
        raise ValueError("Frozen annotation guide differs; create a new version")
    if not check:
        dataset_path.write_bytes(raw)
        guide_path.write_text(guide, encoding="utf-8")
    for annotator in ("a", "b"):
        rows = packet_rows(data, annotator)
        path = packet_dir / f"annotator_{annotator}.csv"
        if check and not path.is_file():
            raise FileNotFoundError(path)
        validate_packet(path, rows)
        if not path.exists() and not check:
            write_csv(path, FIELDS, rows, bom=True)
        declaration_path = packet_dir / f"annotator_{annotator}.json"
        if check and not declaration_path.is_file():
            raise FileNotFoundError(declaration_path)
        if not declaration_path.exists() and not check:
            declaration_path.write_text(
                json.dumps(
                    {
                        "person_ref": "",
                        "completed_at": "",
                        "independent_declaration": None,
                        "used_model_assistance": None,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
    manifest = {
        "version": VERSION,
        "dataset_sha256": digest_bytes(raw),
        "guide_sha256": digest_bytes(guide.encode("utf-8")),
        "professions": {name: 10 for name in PROFESSIONS},
        "groups": 30,
        "jobs": 90,
        "groups_per_annotator": 30,
        "split": {"dev": {"groups": 18, "jobs": 54}, "holdout": {"groups": 12, "jobs": 36}},
        "source_isolation": "Entire resume families are assigned to one split",
        "families": data["families"],
        "annotation_status": "pending_two_independent_people",
        "model_generated_labels": False,
    }
    manifest_path = packet_dir / "manifest.json"
    if check and not manifest_path.is_file():
        raise FileNotFoundError(manifest_path)
    if manifest_path.exists():
        current = json.loads(manifest_path.read_text(encoding="utf-8"))
        for key in ("version", "dataset_sha256", "guide_sha256", "families", "split"):
            if current.get(key) != manifest[key]:
                raise ValueError(f"Frozen manifest differs at {key}")
    elif not check:
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    result = {"status": "passed", "version": VERSION, "groups": 30, "jobs": 90, "check_only": check}
    print(json.dumps(result, ensure_ascii=False))
    return result


def declaration(packet_dir: Path, annotator: str) -> dict:
    value = json.loads((packet_dir / f"annotator_{annotator}.json").read_text(encoding="utf-8"))
    if (
        not value.get("person_ref")
        or not value.get("completed_at")
        or value.get("independent_declaration") is not True
        or value.get("used_model_assistance") is not False
    ):
        raise ValueError(f"Annotator {annotator} has no valid independent human declaration")
    return value


def read_labels(data: dict, packet_dir: Path) -> tuple[dict, dict, dict]:
    declarations = [declaration(packet_dir, name) for name in ("a", "b")]
    if declarations[0]["person_ref"] == declarations[1]["person_ref"]:
        raise ValueError("Two distinct human annotators are required")
    all_labels = {}
    for annotator in ("a", "b"):
        expected = packet_rows(data, annotator)
        path = packet_dir / f"annotator_{annotator}.csv"
        validate_packet(path, expected)
        rows = read_csv(path)
        if len(rows) != 90:
            raise ValueError(f"Annotator {annotator} must complete 90 rows")
        grouped = defaultdict(list)
        for row in rows:
            relevance = int(row["relevance_0_to_3"])
            rank = int(row["rank_1_best_to_3"])
            conflict = row["hard_conflict_yes_no_unclear"]
            insufficient = row["insufficient_info_yes_no"]
            if relevance not in range(4) or rank not in (1, 2, 3):
                raise ValueError(f"Invalid relevance/rank at {row['case_id']} {row['job_id']}")
            if conflict not in ("yes", "no", "unclear") or insufficient not in ("yes", "no"):
                raise ValueError(
                    f"Invalid conflict/information label at {row['case_id']} {row['job_id']}"
                )
            if (conflict != "no" or insufficient == "yes") and not row["rationale"].strip():
                raise ValueError(f"Rationale required at {row['case_id']} {row['job_id']}")
            grouped[row["case_id"]].append(rank)
            all_labels[(annotator, row["case_id"], row["job_id"])] = {
                "relevance": relevance,
                "rank": rank,
                "hard_conflict": conflict,
                "insufficient_info": insufficient,
                "rationale": row["rationale"].strip(),
            }
        if any(sorted(ranks) != [1, 2, 3] for ranks in grouped.values()):
            raise ValueError(f"Annotator {annotator} has duplicate or missing ranks in a group")
    keys = [(case["case_id"], job["job_id"]) for case in data["cases"] for job in case["jobs"]]
    if any(("a", *key) not in all_labels or ("b", *key) not in all_labels for key in keys):
        raise ValueError("Annotation keys do not match the frozen dataset")
    agreement = {
        field: round(
            mean(all_labels[("a", *key)][field] == all_labels[("b", *key)][field] for key in keys),
            4,
        )
        for field in ("relevance", "rank", "hard_conflict", "insufficient_info")
    }
    agreement["whole_group_rank_order"] = round(
        mean(
            [all_labels[("a", case["case_id"], job["job_id"])]["rank"] for job in case["jobs"]]
            == [all_labels[("b", case["case_id"], job["job_id"])]["rank"] for job in case["jobs"]]
            for case in data["cases"]
        ),
        4,
    )
    return all_labels, agreement, {"a": declarations[0], "b": declarations[1]}


def review_rows(data: dict, labels: dict, packet_dir: Path) -> list[dict]:
    existing = {
        (row["case_id"], row["job_id"]): row
        for row in (
            read_csv(packet_dir / "review.csv") if (packet_dir / "review.csv").exists() else []
        )
    }
    rows = []
    for case in data["cases"]:
        for job in case["jobs"]:
            key = (case["case_id"], job["job_id"])
            a, b = labels[("a", *key)], labels[("b", *key)]
            if any(
                a[field] != b[field]
                for field in ("relevance", "rank", "hard_conflict", "insufficient_info")
            ):
                old = existing.get(key, {})
                rows.append(
                    {
                        "case_id": key[0],
                        "job_id": key[1],
                        "a_relevance": a["relevance"],
                        "b_relevance": b["relevance"],
                        "a_rank": a["rank"],
                        "b_rank": b["rank"],
                        "a_hard_conflict": a["hard_conflict"],
                        "b_hard_conflict": b["hard_conflict"],
                        "a_insufficient_info": a["insufficient_info"],
                        "b_insufficient_info": b["insufficient_info"],
                        "final_relevance": old.get("final_relevance", ""),
                        "final_rank": old.get("final_rank", ""),
                        "final_hard_conflict": old.get("final_hard_conflict", ""),
                        "final_insufficient_info": old.get("final_insufficient_info", ""),
                        "reviewer_ref": old.get("reviewer_ref", ""),
                        "reviewed_at": old.get("reviewed_at", ""),
                        "resolution_note": old.get("resolution_note", ""),
                    }
                )
    write_csv(packet_dir / "review.csv", REVIEW_FIELDS, rows)
    return rows


def final_labels(data: dict, labels: dict, reviews: list[dict]) -> dict:
    reviewed = {(row["case_id"], row["job_id"]): row for row in reviews}
    result = {}
    for case in data["cases"]:
        for job in case["jobs"]:
            key = (case["case_id"], job["job_id"])
            if key not in reviewed:
                result[key] = labels[("a", *key)]
                continue
            row = reviewed[key]
            if not all(
                row.get(field, "").strip()
                for field in ("reviewer_ref", "reviewed_at", "resolution_note")
            ):
                raise ValueError(f"Disagreement review incomplete at {key}")
            if not all(
                row.get(field, "").strip()
                for field in (
                    "final_relevance",
                    "final_rank",
                    "final_hard_conflict",
                    "final_insufficient_info",
                )
            ):
                raise ValueError(f"Final labels incomplete at {key}")
            relevance, rank = int(row["final_relevance"]), int(row["final_rank"])
            if relevance not in range(4) or rank not in (1, 2, 3):
                raise ValueError(f"Invalid final relevance/rank at {key}")
            if row["final_hard_conflict"] not in ("yes", "no", "unclear") or row[
                "final_insufficient_info"
            ] not in ("yes", "no"):
                raise ValueError(f"Invalid final conflict/information label at {key}")
            result[key] = {
                "relevance": relevance,
                "rank": rank,
                "hard_conflict": row["final_hard_conflict"],
                "insufficient_info": row["final_insufficient_info"],
            }
    for case in data["cases"]:
        ranks = sorted(result[(case["case_id"], job["job_id"])]["rank"] for job in case["jobs"])
        if ranks != [1, 2, 3]:
            raise ValueError(f"Final group ranks are not unique at {case['case_id']}")
    return result


def rank_values(values):
    return [
        sum(other < value for other in values) + (values.count(value) + 1) / 2 for value in values
    ]


def ndcg(relevance: list[int], scores: list[float]) -> float | None:
    if len(relevance) != len(scores) or not any(relevance):
        return None
    gains = [
        mean(2 ** relevance[index] - 1 for index, other in enumerate(scores) if other == score)
        for score in sorted(scores, reverse=True)
    ]
    actual = sum(gain / math.log2(index + 2) for index, gain in enumerate(gains))
    ideal = sum(
        (2**value - 1) / math.log2(index + 2)
        for index, value in enumerate(sorted(relevance, reverse=True))
    )
    return actual / ideal if ideal else None


def spearman(relevance: list[int], scores: list[float]) -> float | None:
    if len(set(relevance)) < 2 or len(set(scores)) < 2:
        return None
    return correlation(rank_values(relevance), rank_values(scores))


def model_predictions(data: dict) -> dict:
    embedding = BGEEmbeddingClient()
    engines = {"1.1": MatchingEngine(embedding), "1.3": EvidenceMatchingEngine(embedding)}
    result = {}
    for case in data["cases"]:
        candidate = CandidateProfile.model_validate(case["candidate"])
        preferences = Preferences.model_validate(case["preferences"])
        document = ResumeDocument(
            source_id=f"resume:{case['resume_id']}",
            text=case["resume_text"],
            lines=tuple(
                (f"line:{index}", line)
                for index, line in enumerate(case["resume_text"].splitlines(), 1)
            ),
        )
        for job in case["jobs"]:
            profile = JobProfile.model_validate(job["profile"])
            scores = {
                version: engine.match(candidate, profile).score
                for version, engine in engines.items()
            }
            conditions = compare_conditions(job["text"], preferences, profile.job_index)
            education = compare_education(
                profile.education_requirement, job["text"], candidate, document, profile.job_index
            )
            if education:
                conditions.append(education)
            result[(case["case_id"], job["job_id"])] = {
                "scores": scores,
                "hard_conflict": any(condition.status == "conflict" for condition in conditions),
                "conditions": [
                    {"key": condition.key, "status": condition.status} for condition in conditions
                ],
            }
    return result


def metrics(
    data: dict, labels: dict, agreement: dict, declarations: dict, predictions: dict
) -> dict:
    versions = {}
    for version in ("1.1", "1.3"):
        partitions = {}
        for split in ("all", "dev", "holdout"):
            cases = [case for case in data["cases"] if split == "all" or case["split"] == split]
            ndcg_values, rho_values, top_hits = [], [], []
            for case in cases:
                scored = []
                for job in case["jobs"]:
                    key = (case["case_id"], job["job_id"])
                    score = predictions[key]["scores"][version]
                    if score is not None:
                        scored.append((labels[key]["relevance"], score))
                if len(scored) != 3:
                    continue
                relevance, scores = zip(*scored, strict=True)
                value = ndcg(list(relevance), list(scores))
                if value is not None:
                    ndcg_values.append(value)
                rho = spearman(list(relevance), list(scores))
                if rho is not None:
                    rho_values.append(rho)
                best = max(scores)
                top_hits.append(
                    any(
                        labels[(case["case_id"], job["job_id"])]["rank"] == 1
                        and predictions[(case["case_id"], job["job_id"])]["scores"][version] == best
                        for job in case["jobs"]
                    )
                )
            partitions[split] = {
                "groups": len(cases),
                "ndcg_at_3": round(mean(ndcg_values), 4) if ndcg_values else None,
                "ndcg_denominator": len(ndcg_values),
                "spearman": round(mean(rho_values), 4) if rho_values else None,
                "spearman_denominator": len(rho_values),
                "top1_accuracy": round(mean(top_hits), 4) if top_hits else None,
                "top1_denominator": len(top_hits),
            }
        versions[version] = partitions
    conflict = Counter()
    insufficient = Counter()
    for case in data["cases"]:
        for job in case["jobs"]:
            label = labels[(case["case_id"], job["job_id"])]["hard_conflict"]
            if labels[(case["case_id"], job["job_id"])]["insufficient_info"] == "yes":
                insufficient["yes"] += 1
                insufficient["score_defined"] += (
                    predictions[(case["case_id"], job["job_id"])]["scores"]["1.3"] is not None
                )
            if label == "unclear":
                conflict["unclear"] += 1
            else:
                predicted = predictions[(case["case_id"], job["job_id"])]["hard_conflict"]
                actual = label == "yes"
                conflict[
                    "tp"
                    if actual and predicted
                    else "fn"
                    if actual
                    else "fp"
                    if predicted
                    else "tn"
                ] += 1
    volatility = {
        "top1_changed": 0,
        "shared_groups": 0,
        "pairwise_inversions": 0,
        "comparable_pairs": 0,
    }
    for case in data["cases"]:
        pairs = [
            (job["job_id"], predictions[(case["case_id"], job["job_id"])]["scores"])
            for job in case["jobs"]
        ]
        if any(score["1.1"] is None or score["1.3"] is None for _, score in pairs):
            continue
        volatility["shared_groups"] += 1
        top = {
            version: max(range(3), key=lambda index: pairs[index][1][version])
            for version in ("1.1", "1.3")
        }
        volatility["top1_changed"] += top["1.1"] != top["1.3"]
        for left in range(3):
            for right in range(left + 1, 3):
                a = pairs[left][1]["1.1"] - pairs[right][1]["1.1"]
                b = pairs[left][1]["1.3"] - pairs[right][1]["1.3"]
                if a and b:
                    volatility["comparable_pairs"] += 1
                    volatility["pairwise_inversions"] += a * b < 0
    return {
        "version": data["version"],
        "dataset_sha256": digest_bytes(dataset_bytes(data)),
        "status": "completed",
        "evidence": "Two declared independent human annotators followed by disagreement review",
        "annotators": {name: value["person_ref"] for name, value in declarations.items()},
        "groups": len(data["cases"]),
        "jobs": sum(len(case["jobs"]) for case in data["cases"]),
        "label_agreement": agreement,
        "ranking": versions,
        "hard_conflict": {
            **dict(conflict),
            "effective_denominator": conflict["tp"]
            + conflict["fn"]
            + conflict["fp"]
            + conflict["tn"],
            "positive_denominator": conflict["tp"] + conflict["fn"],
            "miss_rate": round(conflict["fn"] / (conflict["tp"] + conflict["fn"]), 4)
            if conflict["tp"] + conflict["fn"]
            else None,
        },
        "information_insufficiency": dict(insufficient),
        "ranking_volatility_1_1_vs_1_3": volatility,
        "notes": [
            "Metrics are restricted to their stated denominators",
            "Unclear hard-conflict labels are excluded from that metric",
        ],
    }


def evaluate(dataset_path: Path = DATASET, packet_dir: Path = PACKET, *, scorer=None) -> dict:
    data = json.loads(dataset_path.read_text(encoding="utf-8"))
    labels, agreement, declarations = read_labels(data, packet_dir)
    reviews = review_rows(data, labels, packet_dir)
    final = final_labels(data, labels, reviews)
    predictions = (scorer or model_predictions)(data)
    if set(predictions) != set(final):
        raise ValueError("Model prediction keys do not match final labels")
    report = metrics(data, final, agreement, declarations, predictions)
    report["audit"] = {
        "annotator_a_csv_sha256": digest_bytes((packet_dir / "annotator_a.csv").read_bytes()),
        "annotator_b_csv_sha256": digest_bytes((packet_dir / "annotator_b.csv").read_bytes()),
        "annotator_a_declaration_sha256": digest_bytes(
            (packet_dir / "annotator_a.json").read_bytes()
        ),
        "annotator_b_declaration_sha256": digest_bytes(
            (packet_dir / "annotator_b.json").read_bytes()
        ),
        "review_csv_sha256": digest_bytes((packet_dir / "review.csv").read_bytes()),
    }
    (packet_dir / "predictions.json").write_text(
        json.dumps(
            {f"{case_id}/{job_id}": value for (case_id, job_id), value in predictions.items()},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    report_bytes = dataset_bytes(report)
    (packet_dir / "metrics.json").write_bytes(report_bytes)
    manifest_path = packet_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["annotation_status"] = "completed"
    manifest["metrics_sha256"] = digest_bytes(report_bytes)
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {"status": "completed", "output": str(packet_dir / "metrics.json")}, ensure_ascii=False
        )
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--packet", type=Path, default=PACKET)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--evaluate", action="store_true")
    args = parser.parse_args()
    if args.evaluate:
        evaluate(args.dataset, args.packet)
    else:
        generate(args.dataset, args.packet, check=args.check)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
