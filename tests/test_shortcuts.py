"""Prompt-only leakage probes. Hold out entire seeds across all families."""

import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_union

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.registry import discover_envs


def probe(name, rows):
    train, test = ([(text, y) for i, text, y in rows if (i % 5 < 3) == split]
                   for split in (True, False))
    x, y = zip(*train)
    held, truth = zip(*test)
    features = make_union(TfidfVectorizer(ngram_range=(1, 2), min_df=2),
                          TfidfVectorizer(analyzer="char", ngram_range=(3, 4), min_df=3))
    model = LogisticRegression(solver="liblinear", random_state=0).fit(features.fit_transform(x), y)
    auc = roc_auc_score(truth, model.decision_function(features.transform(held)))
    print(f"{name} held-out n={len(held)} AUC={auc:.8f}", flush=True)
    assert 0.45 <= auc <= 0.55


def test_shortcuts():
    registry = discover_envs()
    assert len(registry) >= 20
    overall, restraint, faults = [], [], []
    kinds = defaultdict(list)
    for name, gen in registry.items():
        labels = []
        for i in range(5000 if name in ("restraint_triage_gym", "nftables_firewall_policy") else 1000):
            seed, tier = 100000 + i, 1 + i % 4
            task = gen.generate(seed, tier)
            if i < 4:
                assert task == gen.generate(seed, tier)
            assert str(seed) not in "\n".join([task.prompt, *task.setup_files, *task.setup_files.values()])
            row = (i, task.prompt, task.expect_no_mutation)
            if i < 1000:
                labels.append(task.expect_no_mutation)
                overall.append(row)
            if name == "restraint_triage_gym":
                restraint.append(row)
                kinds[task.metadata["params"]["kind"]].append(task.expect_no_mutation)
            if name == "nftables_firewall_policy" and not task.expect_no_mutation:
                ports = task.setup_files[task.metadata["root"] + "/conf.d/ports.nft"]
                faults.append((i, task.prompt, "ipv4_addr" in ports))
        print(f"{name} {mean(labels):.1%}", flush=True)
        assert 0.15 <= mean(labels) <= 0.25
        assert all(0 < sum(labels[d::10]) < len(labels[d::10]) for d in range(10))
    assert set(kinds) == set("ABCD")
    for kind, labels in kinds.items():
        print(f"template {kind} {mean(labels):.2%}")
        assert 0.15 <= mean(labels) <= 0.25
    assert all({label for i, _, label in faults if i % 2 == parity} == {True, False} for parity in (0, 1))
    probe("global", overall)
    probe("restraint", restraint)
    probe("nft fault", faults)


def test_balanced_restraint_pairs():
    gen = discover_envs()["restraint_triage_gym"]
    kinds = defaultdict(int)
    for healthy, broken in gen.balanced_pairs(range(100000, 101000)):
        kind = healthy.metadata["params"]["kind"]
        assert kind == broken.metadata["params"]["kind"]
        assert healthy.expect_no_mutation and not broken.expect_no_mutation
        assert not healthy.reference_files and broken.reference_files
        kinds[kind] += 1
    print("balanced restraint pairs", dict(kinds))
    assert set(kinds) == set("ABCD") and min(kinds.values()) >= 20
