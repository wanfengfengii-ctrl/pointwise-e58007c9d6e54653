# 松桥社区共绘墙

文化站的值班员按当天实际墙面开画，画师核对校样后正式落笔，主持人处理误笔。活动页使用发布员选定的固定图稿。服务使用 Python 3.11 标准库和 SQLite，仅监听 `127.0.0.1`。

## 运行

将 `python3` 指向 Python 3.11，从项目根目录运行完整回归和当天演示。

```sh
python3 -B check_project.py
python3 -B -m examples.demo
```

回归入口随交付工程提供。演示在系统临时目录建库，通过实际环回 HTTP 请求办理八步业务，并在重开服务后领取原图。

需要保留现场画布时，选择可写目录中的数据库路径。重开服务时传入同一路径。初始化只建缺少的表，保留已提交的业务记录。

```sh
python3 -B -m canvas.http --db /tmp/songqiao-mural.sqlite3 --port 8000
```

## 公开 HTTP 接口

写入使用 `Content-Type: application/json`。坐标是 `[行, 列]`，从零开始。行列数为正整数。画布号、草稿号、操作号以及色名为非空白 UTF-8 字符串。色板是不同色名的数组，背景须在色板中。修订号和发布号是服务分配的正整数。

点绘使用 `{"kind":"point","cell":[0,2],"color":"black"}`。填色使用 `{"kind":"fill","seed":[0,0],"color":"blue"}`。下表中的 `edit` 接收其中一种。

| 方法与路径 | 参数 | 成功结果 |
| --- | --- | --- |
| `POST /open` | `canvas_id`, `rows`, `cols`, `background`, `palette`, `protected` | `canvas_id`, `revision_id`, `pixels` |
| `GET /view` | 查询 `canvas_id`，可选 `revision_id` | `canvas_id`, `revision_id`, `pixels` |
| `POST /preview` | `canvas_id`, `draft_id`, `base_revision_id`, `edit` | `canvas_id`, `draft_id`, `base_revision_id`, `pixels`, `changed_cells` |
| `POST /apply` | `canvas_id`, `operation_id`, `edit` | `canvas_id`, `operation_id`, `revision_id`, `sequence` |
| `POST /undo` | `canvas_id`, `operation_id`, `target_id` | `canvas_id`, `operation_id`, `target_id`, `revision_id` |
| `POST /publish` | `canvas_id`, `revision_id` | `publication_id`, `canvas_id`, `revision_id`, `artwork_base64` |
| `GET /fetch` | 查询 `publication_id` | 与对应发布相同的归档内容和出处 |
| `POST /color-window` | `window_id`, `source_canvas_id`, `target_canvas_id`, `row`, `start_col`, `end_col` | `window_id`, `layer_policy`, `source_revision_id`, `target_revision_id` |

例如值班员可以提交样例的五格配置。

```sh
curl -sS http://127.0.0.1:8000/open -H 'Content-Type: application/json' -d '{"canvas_id":"wall","rows":1,"cols":5,"background":"white","palette":["white","black","blue","green","yellow"],"protected":[]}'
```

成功答复为 200。拒绝答复含 `error.code` 与 `error.message`。非法参数、未知草稿基础或不存在的撤笔目标返回 400。无效选稿出处返回 400，错误码为 `publication_source_rejected`。重复画布号和同号异参返回 409。未找到的读图、图稿或路径返回 404。创建、编辑、撤笔和发布在各自事务中提交。

## 借色窗口径

`POST /color-window` 在两面已开画的墙之间开一扇固定单向窗：从源墙的一行横带 `[start_col, end_col)` 借色，盖到目标墙同坐标格上。横带须非空、在两墙界内且不含保护格，两墙色板的色名集合须相同，源墙与目标墙须不同。每面墙至多参加一扇窗，无论担任源还是目标。全服务选定一种叠放口径，回执中的 `layer_policy` 公布该口径；本服务固定为 `underlay`，即借色位于目标墙全部本地笔之下。

开窗成功生成一份目标墙正式修订，回执给出窗号、口径、开窗时的源墙修订号和新建目标修订号。同窗号同参按首次回执重放（重开服务后同样办理）；同窗号改参、或新窗涉及已参窗的墙面返回 409；其他无效请求返回 400。拒绝不写入任何修订，两墙版头保持原样。

源墙的正式落笔或撤笔一旦改变目标可见图，源、目标两份正式修订在同一事务内提交；目标可见图不变时不新增目标修订。目标墙的填色按受理时的可见格色取区，撤笔只去掉该本地笔并保留其余笔的原覆盖，露出的借色取源墙当前正式格色；同色落笔同样保有覆盖。历史修订仍可按修订号读图，发布与领取继续以固定修订交稿，开窗前的已发图稿不受影响。

## 场景与计算口径

1. 值班员按五格样例建画。首图五格全白，保护格也用背景色初始化。
2. 画师读到首个正式修订，指定该修订暂存蓝色点绘校样。
3. 画师核对校样变蓝一格及差异 `[[0,0]]`，公共图仍全白。同画布同草稿号的下一次成功校样更新绑定，非法校样保留原绑定。
4. 画师正式在列 2 点黑，用操作首执核对新修订。
5. 另一位画师从列 0 填蓝，得到蓝蓝黑白白。
6. 主持人撤黑，得到蓝蓝白白白。另一位画师从列 4 填绿得到蓝蓝绿绿绿。撤蓝后得到白白绿绿绿。
7. 发布员选择第 5 步的历史正式修订收录，即使当前图已经变化。
8. 活动页重开后按原发布号继续领取蓝蓝黑白白的原图稿及修订出处。

填色从基础图的种子原色出发，只访问上、下、左、右方向的同色可涂格。保护格和异色会隔开区域，种子和点绘目标必须在界内且可涂。格色使用精确色名比较。校样在明确选定的历史图上生成，按行列返回确有色值变化的格位。正式编辑使用受理时的当前图，同色覆盖也拥有当次贡献。撤笔后，同格显示最后受理的有效笔所涂的色。历史修订可继续读图或选稿。

编辑和撤笔各有按画布定域的操作号空间。同号同参返回当次原首执，当前修订保持。JSON 字段顺序不影响参数判定。用新撤笔号再次撤同一真实目标会产生格色相同的新修订。图稿解码后是 UTF-8 JSON，字段依次为 `rows`、`cols`、`pixels`，格色按行列排列。同一修订渲染出的字节确定，已发布字节始终从归档领取。
