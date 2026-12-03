# LLM-driven electronics design — исследование инструментов, 2026-12-03

Статус: исследование, не ADR, не решение о переходе на новую EDA. База rev-1.1 b4ff24bdb264682e20cf84951e0e365843ff1a38. Аппаратная часть, firmware, as-built и принятые решения неизменны.

## Кандидаты

| Инструмент | Интерфейс / функции | Лицензия, состояние, ограничения |
|---|---|---|
| [Perfboard Studio](https://github.com/medinstech/perfboard-studio) | Python, GUI, CLI, MCP, .perf; perfboard/stripboard/breadboard; schematic, ERC/DRC/LVS, placement, routing, шесть типов проводников, locking, 2D/3D, guide/PDF/STEP | Apache-2.0, модели CC-BY-SA-4.0; [0.28.0](https://pypi.org/project/perfboard-studio/0.28.0/), коммит 2 декабря 2026. Pre-alpha, автор прямо отмечает отсутствие физической сборки по guide. |
| [KiEdit](https://github.com/blueberrye-io/kiedit) | Python 3.13, .kiedit JSON, PathFinder, simulated annealing/HPWL, DSU, SVG, KiCad export | MIT, один видимый коммит 5 ноября 2026, нестабильный API. Независимый LVS и locking проверять отдельно. |
| [Perfboard Designer](https://github.com/MaurerKrisztian/perfboard-designer) | TS/Node, local browser, JSON, MCP, модули, strip cuts, expectNets, PNG/SVG/PDF/GLB | ISC, коммиты 29 ноября 2026. Автоматический оптимизатор не подтверждён. |
| [Boardwright](https://github.com/Naam/boardwright) | Python stdlib, JSON, CLI, maze router, mini-ERC, HTML/SVG/PNG | MIT, видимый коммит 1 июня 2026. Абсолютные координаты выводов, простые courtyards, нет подтверждённого autoplace и независимой принципиальной схемы. |
| [VeroRoute](https://sourceforge.net/projects/veroroute/) | C++/Qt, Linux/Windows, netlist, интерактивная трассировка, проверка соединений | GPLv3, обновление 7 мая 2026, API/headless не подтверждены. |
| [StripForge](https://github.com/SomerledDesign/StripForge) | KiCad 10, CLI, B.Cu strips, cuts, links, mirrored build sheet | Beta 0.3.0; одна физическая плата по сообщению автора; stripboard only; лицензию уточнить. |
| [KiCad perfboard template](https://github.com/mrRobot62/KiCad_Perfboard_2.54_Template) | KiCad 10, 2.54 mm, wiring layers, DRC | MIT, 1.0.0; визуальная сетка не строгое ограничение. |
| [DIYLC](https://github.com/bancika/diy-layout-creator) | Java, perfboard/point-to-point, netlist, virtual meter, plugins, AI assistant | GPLv3, v6.9.0 30 октября 2026; независимый LVS и autorouter не подтверждены. |
| [Fritzing](https://github.com/fritzing/fritzing-app) | GUI, breadboard/stripboard/PCB, XML .fz/.fzz, custom .fzp/SVG | GPLv3, платные готовые дистрибутивы; headless perfboard optimization не подтверждена. |
| [VeeCAD](https://veecad.com/) | Windows, netlist-driven stripboard/matrix | Бесплатный, исходники доступны; актуальная лицензия/релиз/Wine требуют проверки. |
| [LochMaster](https://www.saelig.com/product/ES006.htm) | Windows, ручная компоновка | Proprietary, 4.0, $79.95 у продавца; API не подтверждён. |
| [Striprouter-cpp](https://github.com/rogerdahl/striprouter-cpp) | .circuit text, --nogui, GA, two-layer SVG | MIT, старый эксперимент, stripboard и ограниченные типы проводов. |
| [ProtoPlanner](https://github.com/HusainBeepBop/ProtoPlanner) | Python/Tk GUI, grid, PNG/PS | MIT; schematic_import отмечен stub, не считать полным autorouter. |
| [BlackBoard](https://github.com/mpue/blackboard) | Java, perfboard, schematic | Исторический проект, современная автоматизация не подтверждена. |

## EDA / схемы / агенты

- [KiCad CLI 10](https://docs.kicad.org/10.0/en/cli/cli.html): sch erc, sch export netlist, pcb drc --schematic-parity, SVG/PDF. [IPC](https://dev-docs.kicad.org/en/apis-and-binding/ipc-api/for-addon-developers/): в 9/10 GUI PCB, schematic/headless IPC относится к 11. kipy, legacy pcbnew, offline kiutils / [kicad-sch-api](https://github.com/circuit-synth/kicad-sch-api).
- [SKiDL 3.0](https://devbisme.github.io/skidl/skidl-three-dot-zero-dot-zero-release-2026-10-16.html): MIT, Python, ERC/netlist/editable KiCad schematic; не физическая компоновка.
- [atopile](https://github.com/atopile/atopile): MIT, .ato, electrical constraints, KiCad output, не solver ручного монтажа.
- [tscircuit](https://github.com/tscircuit/tscircuit): MIT, TSX, circuit-json, CLI, placement/routing/SVG; PCB semantics.
- [Circuit-Synth](https://github.com/circuit-synth/circuit-synth): Python, KiCad generation, agent workflows.
- [EasyEDA Pro CLI](https://github.com/easyeda/easyeda-client-cli), [docs](https://prodocs.easyeda.com/en/api/guide/cli.html): Pro desktop >=4.1.70, JS extension API, JSON, stdio/HTTP MCP. Не Standard JSON; [Standard format](https://docs.easyeda.com/en/DocumentFormat/2-EasyEDA-Schematic-File-Format/).
- KiCad MCP: [Seeed](https://github.com/Seeed-Studio/kicad-mcp-server), [Akhil](https://github.com/Akhil-Chaturvedi/KiCad-EDA-MCP), [tylerwagler](https://github.com/tylerwagler/KiCad-MCP), [HackInvent](https://github.com/HackInvent/kicad-mcp), [lucatib](https://github.com/lucatib/kicad-mcp). Сравнивать file API vs live IPC, конкретные tools, лицензии и pinned revision.
- [KiCadRoutingTools](https://github.com/drandyhaas/KiCadRoutingTools), [Freerouting](https://github.com/freerouting/freerouting), [kicad-tools](https://github.com/2AMLogic/kicad-tools), [gridroute](https://github.com/janekm/gridroute), [pcb-layout-skill](https://github.com/studio-edul/pcb-layout-skill): PCB routing/placement/automation, не perfboard physical semantics.
- Schemdraw, Lcapy, KiBot, ngspice: schematic illustration, linear analysis, document generation, simulation respectively. Не заменяют physical validator.
- Reverse engineering: [pcb-retrace](https://github.com/dev-lab/pcb-retrace), [PCB-RevEng](https://github.com/gamerpaddy/PCB-RevEng), [PRISM](https://github.com/KamMalinski/PRISM), [pcb-reverse-engineering](https://github.com/ShadowsKeep/pcb-reverse-engineering), [retrace](https://github.com/ericrihm/retrace). OpenCV calibration/homography/hole lattice; подтвердить неизвестные соединения измерениями.

## Интеграция и варианты архитектуры (предложения, не принятые решения)

Perfboard Studio: [MCP docs](https://github.com/medinstech/perfboard-studio/blob/main/docs/MCP.md), [server code](https://github.com/medinstech/perfboard-studio/blob/main/src/perfboard_studio/mcp/server.py).
```sh
uvx --from 'perfboard-studio[mcp]==0.28.0' perfboard-studio-mcp
```
Документированы import_netlist, place_component, set_component_locked, optimize_placement, autoroute, reroute, run_erc, run_drc, run_lvs, generate_guide, export_pdf, export_netlist, snapshot/restore. Проверять errors даже при ok:true. reroute заменяет старую медь: lock компонента не доказательство неизменности проводников. Нужен независимый diff baseline.
Perfboard Designer: `npx -y perfboard-designer-mcp`, [MCP docs](https://github.com/MaurerKrisztian/perfboard-designer/blob/main/mcp/README.md): edit_project atomic, get_pin_positions, validate_project(expectNets), make_share_link. Local JSON вместо публикации.
Boardwright: `boardwright build board.json -o layout.html`, `boardwright verify board.json --netlist`, `boardwright verify board.json --png layout`.
ChatGPT web custom MCP полный read/write: Business/Enterprise/Edu по [OpenAI Help](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt), Pro ограниченный read/fetch; локальный shell/Codex может использовать stdio. Поиск каталога apps не выявил релевантного EDA. GitHub connection доступен, не solver.

1. Проверить pinned Perfboard Studio; затем Boardwright (простой CLI), KiEdit (ядро Python), Perfboard Designer (GUI/MCP), VeroRoute (ручная проверка). KiCad — электрическая модель и будущая PCB.
2. При необходимости canonical JSON: grid integer hole indices + integer micrometers for bodies; local pins/orientation/height/side, fixed placements and conductors, board pads/strips/cuts, keepouts, independent intended nets, measurements/provenance/unknowns. Derive views, net extraction, BOM. GND и BAT- не объединять (ACS712 component, не проводник одной логической цепи).
3. OR-Tools CP-SAT (Apache-2.0) или Z3 (MIT): enumerate feasible poses, exactly-one per part, at-most-one per occupied cell, immutable poses/conductors. Lexicographic objective: feasibility, unrouted nets, rework, risky bridges, length/bends/access. FEASIBLE != OPTIMAL, UNKNOWN != infeasible. Pin versions/seed/single worker; independent validation.
4. Routing graph (hole, side), explicit conductive pads, wire segments, insulation/crossings, A*/Dijkstra, negotiated congestion/rip-up, multi-terminal trees. Non-plated holes not automatically connected. Independent DSU extracts actual connectivity vs expected partition. Separate geometry and electrical graph.
5. Shapely, NetworkX/stdlib graph, Pydantic/JSON Schema, SVG+CairoSVG, OpenCV. Optional thin MCP on CLI with compact batched ops, stable IDs, bounded outputs and snapshots. Mirror bottom horizontally with x'=W-1-x plus fiducials. No guarantee of electrical/thermal/physical safety from geometry alone.
6. Estimate, not commitment: basic schema+checker+render 2–5 person-days; placement/routing integration 1–3 weeks; robust assembly-aware toolkit 1–3 months. Prefer reuse.
7. Acceptance fixture: hypothetical 20x14 board, region x=5..19 y=0..4, blockers (5,0),(6,0),(7,0),(10,2). Python exhaustive rectangle search executed: Q1=(8,0,2,3), C1=(11,0,2,3), R1=(13,0,1,4), R2=(14,0,1,4), R3=(15,0,1,4). Bounds and overlap assertions passed. No actual netlist/pin coordinates supplied, so geometry only. Test injected opens/shorts, wrong pin mapping, off-grid, locked move, invalid cuts, mirrors, unknown evidence, deterministic canonical output, independent LVS, current/heat constraints.
8. No third-party EDA installation/execution or physical testing performed. Selected primary README, source/manifest/docs and commit history reviewed via public web/Exa; complete release/license/commit audit of secondary projects remains incomplete. All integration commands are documented examples, not executed tests.
