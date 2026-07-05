# -*- coding: utf-8 -*-
"""从概念卡 frontmatter 的 depends_on 自动生成 06-学习路线与图谱/概念图谱.md
用法: 在 量化知识库/ 目录下运行 python3 90-附件/生成图谱.py
"""
import glob, re, os, collections
notes = {}
for f in glob.glob('0[0-3]-*/**/*.md', recursive=True):
    t = open(f, encoding='utf-8').read()
    name = os.path.splitext(os.path.basename(f))[0]
    fm = t.split('---')[1] if t.startswith('---') else ''
    dep = re.search(r'depends_on:\s*\[([^\]]*)\]', fm)
    dom = re.search(r'domain:\s*"?([^\n"]+)"?', fm)
    deps = [d.strip().strip('"\'') for d in dep.group(1).split(',')] if dep and dep.group(1).strip() else []
    notes[name] = (dom.group(1).strip() if dom else '?', deps)
all_names = set(notes)
lines = ["---", "type: meta", "tags: [量化, MOC, 图谱]", "---",
         "# 概念图谱（由 frontmatter depends_on 自动生成）", "",
         "> 箭头方向：前置 → 当前。重新生成：`python3 90-附件/生成图谱.py`。", ""]
domains = collections.defaultdict(list)
for n, (d, deps) in notes.items(): domains[d].append(n)
for dom in sorted(domains):
    lines += [f"## {dom}", "```mermaid", "graph LR"]
    # 安全ID: 连字符/特殊字符的概念名会破坏 GitHub 的 mermaid 解析, 统一用 nX["标签"] 形式
    ids = {}
    def nid(name):
        if name not in ids:
            ids[name] = f"n{len(ids)}"
        return f'{ids[name]}["{name}"]'
    for n in sorted(domains[dom]):
        for dep in notes[n][1]:
            if dep in all_names:
                lines.append(f'  {nid(dep)} --> {nid(n)}')
    lines += ["```", ""]
open('06-学习路线与图谱/概念图谱.md', 'w', encoding='utf-8').write('\n'.join(lines))
print(f"概念卡 {len(notes)} | 边 {sum(1 for n in notes for d in notes[n][1] if d in all_names)}")
