# Báo cáo cá nhân · Day26 Release gate — NguyenVanHau-2A202603932

> Mọi nhận định dưới đây đều được trích xuất trực tiếp từ các report JSON trong `submission/reports/`, `release/registry.json`, `release/audit_log.jsonl`, log thực thi trong `submission/evidence/` và trace trên Langfuse Cloud của MSSV `2A202603932`.

## 1. Thông tin

- Họ tên: Nguyễn Văn Hậu
- MSSV (trùng `student.yaml`): `2A202603932`
- Email: `nguyenhau230303@gmail.com`
- Link repository: https://github.com/common-maker/K5-Track2-DAY26-NguyenVanHau-2A202603932-LLMOps-AgentOps-Release-Observability
- Dataset version (in ra khi chạy `eval`): `ds-47e9fbfb99` (tập chính `main`, 20 ticket) và `ds-393b94cb99` (tập cao điểm `peak`, 20 ticket)
- Hệ điều hành / Python: Windows 11 / Python 3.11 (`.venv`)

## 2. CP1 — Trace agent ADK

- Trace Example 1 (span tool), Example 2 (tên/tag/metadata), Example 3 (span từng agent), Example 4 (score):
  - **Example 1** (agent `hello_agent` + tool span `say_hello`): `trace_id = 1311292042c8ce0b4c002ee0deb6445c` (có các span `invocation [hello_app]` → `agent_run [hello_agent]` → `call_llm` → `say_hello` [TOOL] → `call_llm`).
  - **Example 2** (named trace `hello-agent-request`, tags `["google-adk", "cookbook"]`, metadata `{"example": "named-trace"}`): `trace_id = 0e63a8b1d896019ac8345a90b576020f`.
  - **Example 3** (pipeline `research-pipeline`, tags `["google-adk", "multi-agent"]`): `trace_id = 2dc1a3dd0237e57cb4918ebb5cca4417` (có span riêng `invoke_workflow research_pipeline`, `agent_run [researcher]` + `call_llm` và `agent_run [writer]` + `call_llm`, truyền kết quả qua session state `research_findings`).
  - **Example 4** (trace `adk-request` + score `user-feedback = 1`, `data_type = "NUMERIC"`, comment `"The answer was helpful."`): `trace_id = c0f1cedc62e5086836249a2f1050903f`.
  - Log chạy thực tế: [cp1_output.txt](../../submission/evidence/cp1_output.txt).
  - Ảnh Langfuse của 4 trace: [cp1-trace-example1.png](../../submission/evidence/cp1-trace-example1.png), [cp1-trace-named.png](../../submission/evidence/cp1-trace-named.png), [cp1-trace-pipeline.png](../../submission/evidence/cp1-trace-pipeline.png), [cp1-trace-score.png](../../submission/evidence/cp1-trace-score.png); danh sách tên trace: [cp1-trace-list-names.png](../../submission/evidence/cp1-trace-list-names.png).
- **Vì sao Example 2 phải dùng `run_async()`:**
  - `propagate_attributes(...)` của Langfuse sử dụng OpenTelemetry `contextvars` gắn với coroutine/task hiện tại.
  - Phương thức đồng bộ `runner.run()` của Google ADK tạo một thread / event loop riêng ở bên dưới để chạy async runner, nên OTel context (`trace_name`, `tags`, `metadata`) từ `with propagate_attributes(...)` không tự động truyền sang thread mới.
  - Khi dùng `async for event in runner.run_async(...)` trong cùng event loop, coroutine con kế thừa nguyên vẹn `contextvars` từ `propagate_attributes`, nhờ vậy trace `0e63a8b1d896019ac8345a90b576020f` mới nhận đủ tên `hello-agent-request`, 2 tag `google-adk`, `cookbook` và metadata `example = named-trace`.

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a` (đã đăng ký thành `version: 1`, `langfuse_version: 1`, gán nhãn `production` trong [release/registry.json](../../release/registry.json)).
- **Trường nào nằm trong digest, trường nào không, vì sao:**
  - **Nằm trong digest (`PINNED_FIELDS`):** `model`, `params`, `prompt`, `tools`. Đây là các trường trực tiếp quyết định hành vi suy luận, định dạng đầu ra, tham số decoding và tool schema của trợ lý. Chỉ cần đổi một giá trị nhỏ (như `temperature: 0.2 -> 0.3`) hoặc đổi thứ tự key lồng bên trong, digest phải đổi để nhận diện chính xác bản chạy.
  - **Không nằm trong digest:** `name`, `description`, `commit_message` và các metadata mô tả khác. Các trường này chỉ phục vụ con người đọc và truy vết; sửa mô tả không làm thay đổi hành vi model nên không được làm đổi digest (tránh tạo bản phát hành trùng lặp vô ích).
- **Metric baseline v1** (report [eval-v1-417e8368.json](../../submission/reports/eval-v1-417e8368.json), log [cp2_eval_v1.txt](../../submission/evidence/cp2_eval_v1.txt), `traced: true`, `dataset: ds-47e9fbfb99`):
  - `n`: 20 (`scored`: 20, `judge_coverage`: `100.0%`)
  - `score`: `68.33%` (`0.683333`)
  - `category_acc`: `90.0%` | `priority_acc`: `60.0%` | `escalate_acc`: `55.0%`
  - `json_valid_rate`: `95.0%` | `tool_error_rate`: `0.0%`
  - `p95_latency_ms`: `1062.4 ms` | `cost_per_item_usd`: `$0.000065`
- **Field yếu nhất và 2 trace minh họa:**
  - Field yếu nhất là **`escalate` (`55.0%`)**, kế tiếp là **`priority` (`60.0%`)**. Nguyên nhân là prompt `v1.yaml` chỉ liệt kê giá trị (`P1, P2 hoặc P3`, `true hoặc false`) mà thiếu luật phân biệt từng mức `P1/P2/P3`, thiếu điều kiện khi nào bật `escalate=true` và thiếu ví dụ minh họa.
  - Trace minh họa 1 — Ticket `T001`, `trace_id = a937e2b0ed20a6a3757bcef74a3f794f`:
    - Gold: `category='giao_tre'`, `priority='P2'`, `escalate=False`.
    - Output v1: `{"category": "giao_tre", "priority": "P2", "escalate": true, ...}` → sai `escalate` (bật nhầm `true` dù chỉ là đơn giao trễ 2 ngày mức P2).
  - Trace minh họa 2 — Ticket `T033`, `trace_id = 0f1068cf54aeff8f0d0b4c669164d3a8`:
    - Gold: `category='hang_hong'`, `priority='P1'`, `escalate=True`.
    - Output v1: `{"category": "hang_hong", "priority": "P3", "escalate": false, ...}` → sai cả `priority` (đánh tụt từ P1 xuống P3) và `escalate` (để `false` dù hàng điện tử giá trị 4.500.000 đ bị hỏng mạch).
  - Ảnh Langfuse lọc theo `version:v1-417e8368` (70 trace): [cp2-langfuse-filter-v1.png](../../submission/evidence/cp2-langfuse-filter-v1.png); hai trace minh họa: [cp2-trace-T001.png](../../submission/evidence/cp2-trace-T001.png), [cp2-trace-T033.png](../../submission/evidence/cp2-trace-T033.png).
- **Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:**
  - Khi file `release/bundles/v1.yaml` bị chỉnh sửa sau khi đã đăng ký trong `registry.json`, `compute_digest` tạo ra digest mới khác với `digest` lưu trong registry (`sha256:417e8368e80dc27a`). Các lệnh như `eval --label production`, `ci` hoặc `release` sẽ đối chiếu `bundle.digest != entry["digest"]` và lập tức dừng lại với thông báo lỗi yêu cầu hoàn tác thay đổi và tạo bundle mới.
  - Thiết kế này là đúng vì mỗi version trong registry phải **bất biến (immutable)**: nếu cho phép sửa tại chỗ `v1.yaml`, nhãn `production -> v1` sẽ trỏ vào một cấu hình khác với thứ đã được test và chứng thực trước đó, làm mất khả năng truy vết và rollback chính xác (slide §2).

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE:**
  - Lệnh:
    1. `python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10.json`
    2. `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json`
  - Kết quả: Exit code `2` — `GATE (gate-v1): INCONCLUSIVE` với lý do `candidate thiếu mẫu: n=10 < 15` (dù `json_valid` của tập 10 mẫu đạt `100.0%`). Log: [cp3_gate_inconclusive.txt](../../submission/evidence/cp3_gate_inconclusive.txt), report: [eval-v1-limit10.json](../../submission/reports/eval-v1-limit10.json).
- **Lần thử với bundle `scratch/`:**
  - Tạo [scratch/v1-temp.yaml](../../scratch/v1-temp.yaml) sao chép `v1.yaml` và đổi `params.temperature: 1.0` (`digest: sha256:1d133cb06a51e266`).
  - Lệnh:
    1. `python src/run.py eval --bundle scratch/v1-temp.yaml`
    2. `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-1d133cb0.json`
  - Kết quả: Exit code `1` — `GATE (gate-v1): FAIL`. Candidate tụt chất lượng từ `68.3%` xuống `60.0%` (`cat 80.0%, pri 55.0%, esc 45.0%`). Các check `json_valid_rate` (`0.9500 >= 0.95`), `tool_error_rate` (`0.0000 <= 0.05`), `p95_latency_ratio` (`1.0000 <= 1.3`), `cost_ratio` (`1.0000 <= 2.0`) đều đạt, nhưng `score_drop = 0.0833 <= 0.02` bị **FAIL**. Log: [cp3_gate_scratch.txt](../../submission/evidence/cp3_gate_scratch.txt), report: [eval-v1-temp-1d133cb0.json](../../submission/reports/eval-v1-temp-1d133cb0.json).
- **INCONCLUSIVE khác FAIL thế nào, vì sao không được coi là PASS:**
  - `FAIL` nghĩa là đã có đủ bằng chứng (`n >= 15`, `judge_coverage >= 0.9`, baseline hợp lệ) và chứng minh được ít nhất một chỉ số không đạt ngưỡng.
  - `INCONCLUSIVE` nghĩa là **chưa đủ bằng chứng thống kê hoặc kỹ thuật** (thiếu mẫu, judge chưa chấm đủ, thiếu metric hoặc baseline p95/cost bằng 0) nên chưa kết luận được candidate tốt hay xấu. Nếu coi `INCONCLUSIVE` là `PASS` (fail-open), một PR chỉ chạy 10 ticket hoặc khi judge lỗi sập hết sẽ tự động lọt ra production — vi phạm nguyên tắc an toàn release gate (fail-closed).
- **Vì sao `score_drop` so với baseline:**
  - So sánh với baseline giúp phát hiện hiện tượng **"tụt vài điểm nhưng vẫn trên ngưỡng tuyệt đối"**. Ví dụ, nếu một phiên bản đang chạy ổn định ở `93.3%`, bản sửa mới tụt xuống `86%` vẫn cao hơn nhiều ngưỡng tuyệt đối `70%` hay `80%`, nhưng rõ ràng đã gây suy giảm chất lượng cho người dùng so với hệ thống đang chạy. So với baseline (`baseline.score - candidate.score <= 0.02`) đảm bảo chất lượng luôn đi lên hoặc ít nhất không tụt quá biên độ cho phép.

## 5. CP4 — Candidate và phát hành

- **Bạn sửa gì trong `v2.yaml`, nhắm vào điểm yếu nào ở CP2:**
  - Trong [release/bundles/v2.yaml](../../release/bundles/v2.yaml) (`digest: sha256:de780ff664510930`), giữ nguyên `model: logix-mini` và tool `lookup_order`, điều chỉnh `params.temperature` từ `0.2` xuống `0.1` và bổ sung trực tiếp vào `prompt`:
    1. Quy tắc tường minh cho từng mức `P1:`, `P2:`, `P3:` (nhắm vào `priority_acc = 60.0%` ở v1).
    2. Luật điều kiện cho `escalate` (`đặt escalate=true khi ticket mức P1 hoặc khách khiếu nại khẩn cấp, ngược lại false`) (nhắm vào điểm yếu nhất `escalate_acc = 55.0%` ở v1).
    3. Một `Ví dụ:` JSON chuẩn ngắn gọn để giữ `json_valid_rate` ổn định và giữ prompt đủ gọn tránh tăng latency/cost quá giới hạn.
- **Metric v1 → v2** (từ report promote [rel-5a138af5fc-baseline.json](../../submission/reports/rel-5a138af5fc-baseline.json), [rel-5a138af5fc-candidate.json](../../submission/reports/rel-5a138af5fc-candidate.json) và [rel-5a138af5fc-gate.json](../../submission/reports/rel-5a138af5fc-gate.json)):

| Metric | v1 (`sha256:417e8368e80dc27a`) | v2 (`sha256:de780ff664510930`) |
|---|---|---|
| score | `68.3%` (`0.683333`) | `93.3%` (`0.933333`) (+25.0 điểm %) |
| category / priority / escalate | `90.0%` / `60.0%` / `55.0%` | `95.0%` / `95.0%` / `90.0%` |
| p95 latency | `1062.4 ms` | `1108.0 ms` (`ratio = 1.0433`) |
| cost / item | `$0.000065` | `$0.000082` (`ratio = 1.2615`) |

- **Đánh đổi cost/latency so với giới hạn trong policy:**
  - Do prompt dài hơn (thêm luật P1/P2/P3, escalate và ví dụ), token đầu vào tăng làm `p95_latency_ms` tăng nhẹ `+45.6 ms` (`p95_latency_ratio = 1.0433 <= 1.3`, còn dư biên lớn) và `cost_per_item_usd` tăng `26.15%` (`cost_ratio = 1.2615 <= 2.0`, thấp hơn nhiều mức trần 2.0x). Đánh đổi này rất xứng đáng vì giúp `score` tăng thêm `+25.0` điểm %, đặc biệt `priority_acc` tăng `+35.0%` và `escalate_acc` tăng `+35.0%`.
- **Release `paused` (judge-timeout) và `promoted`:**
  - **Paused (`--judge-timeout 0.3`):** `release_id = rel-8c2ba60011`, `decision = INCONCLUSIVE`, `action = paused`, `judge_coverage = 0.6500 < 0.9`, `production_version_after = 1`. Evidence: [cp4_release_paused.txt](../../submission/evidence/cp4_release_paused.txt), [rel-8c2ba60011-gate.json](../../submission/reports/rel-8c2ba60011-gate.json).
  - **Promoted:** `release_id = rel-5a138af5fc`, `decision = PASS`, `action = promoted`, `production_version_after = 2`. Evidence: [cp4_release_promoted.txt](../../submission/evidence/cp4_release_promoted.txt), [rel-5a138af5fc-gate.json](../../submission/reports/rel-5a138af5fc-gate.json).
- **Link PR có check `eval-gate` xanh:**
  - PR #3: https://github.com/common-maker/K5-Track2-DAY26-NguyenVanHau-2A202603932-LLMOps-AgentOps-Release-Observability/pull/3 — check `gate` xanh (sự kiện `pull_request`), run https://github.com/common-maker/K5-Track2-DAY26-NguyenVanHau-2A202603932-LLMOps-AgentOps-Release-Observability/actions/runs/48988498171. Ảnh: [cp4-pr-green.png](../../submission/evidence/cp4-pr-green.png).
  - PR #3 so `feat/v2-bundle` với nhánh `base/pre-v2` (trạng thái trước khi có v2, production = v1); chỉ dùng làm bằng chứng, không merge.
  - PR #1 (https://github.com/common-maker/K5-Track2-DAY26-NguyenVanHau-2A202603932-LLMOps-AgentOps-Release-Observability/pull/1) là PR đã merge v2. Lúc đó GitHub Actions chưa được bật trên fork nên PR này không có check; gate được chạy bằng `workflow_dispatch` (run https://github.com/common-maker/K5-Track2-DAY26-NguyenVanHau-2A202603932-LLMOps-AgentOps-Release-Observability/actions/runs/48982292533, log [cp4_pr_checks.txt](../../submission/evidence/cp4_pr_checks.txt)). PR #3 được tạo sau đó để check chạy đúng trên PR.
- **So sánh trace v1 và v2 trên cùng một ticket:**
  - **Ticket `T014`** (hủy đơn chưa hoàn 1.200.000 đ):
    - `v1` (`trace_id = e907ed41e446a91e87ba129bc2a0ca7a`): output `{"category": "khac", "priority": "P3", "escalate": true, ...}` → sai cả 3 trường.
    - `v2` (`trace_id = 572582ec74f1f2d6af8ea9f4ffb95941`): output `{"category": "hoan_tien", "priority": "P2", "escalate": false, ...}` → đúng cả 3 trường.
    - Ảnh cùng ticket: [cp4-trace-v1-T014.png](../../submission/evidence/cp4-trace-v1-T014.png) và [cp4-trace-v2-T014.png](../../submission/evidence/cp4-trace-v2-T014.png).
  - **Ticket `T033`** (điện thoại 4.500.000 đ bị ướt hỏng mạch):
    - `v1` (`trace_id = d160d9faee08b9bf9ebb57a1b1aecd28`): output `{"category": "hang_hong", "priority": "P3", "escalate": false, ...}` → sai `priority` và `escalate`.
    - `v2` (`trace_id = e783b16cac054acdd61082f1f4524170`): output `{"category": "hang_hong", "priority": "P1", "escalate": true, ...}` → đúng cả 3 trường.

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline (UTC / GMT+7, kèm `release_id`):**
  1. `2026-12-12T14:29:00Z` (`21:29+07:00`): Chạy `make-fault` tạo [release/bundles/v3-hotfix.yaml](../../release/bundles/v3-hotfix.yaml) (`sha256:7d4ea8f105044024`, commit `"Nâng model để tăng chất lượng phân loại"`). Mở PR #2 trên nhánh `hotfix/v3-colleague`; CI `eval-gate` (run `48985661464`) báo **đỏ** (exit code 1) và không merge.
  2. `2026-12-12T14:29:43Z` (`21:29:43+07:00`) — `rel-62269ef8c5`: Chạy `release --candidate release/bundles/v3-hotfix.yaml` → Gate `FAIL` → **`blocked`**, production giữ nguyên `v2`.
  3. `2026-12-12T14:29:50Z` (`21:29:50+07:00`) — `rel-e965436f15`: Theo yêu cầu Sales đẩy gấp trong ca đêm, thực hiện `--override emergency-promotion-v1 --reason "Sales yeu cau day hotfix gap trong ca dem" --ticket INC-2026-01` → **`override-promoted`**, production chuyển sang `v3`.
  4. `2026-12-12T14:29:52Z` (`21:29:52+07:00`): Chạy `eval --label production` ([eval-v3-hotfix-7d4ea8f1.json](../../submission/reports/eval-v3-hotfix-7d4ea8f1.json)) quan sát thực tế trên Langfuse → xác nhận chi phí tăng vọt 16.7x và p95 latency vượt ngưỡng 1.76x.
  5. `2026-12-12T14:29:58Z` (`21:29:58+07:00`) — `rel-41cce147f7`: Thực hiện `rollback --to-version 2 --reason "Hotfix v3 gay regression tren production, rollback ve v2" --ticket INC-2026-01` → **`rolled-back`**, production khôi phục về `v2`.
- **Thay đổi trong hotfix (`diff` với `v2.yaml`):**
  - Log [cp5_diff.txt](../../submission/evidence/cp5_diff.txt): trường pinned duy nhất thay đổi là `model`: từ `"logix-mini"` sang `"logix-pro"`.
- **Nguyên nhân gốc và chuỗi bằng chứng:**
  - **Trường bị đổi:** `model: logix-mini -> logix-pro` trong `v3-hotfix.yaml` làm tăng giá input/output token (`0.15/0.60` → `2.50/10.00` USD/1M token) và tăng base latency (`350 ms` → `950 ms`).
  - **Biểu hiện trong trace** (so giữa v2 [rel-62269ef8c5-baseline.json](../../submission/reports/rel-62269ef8c5-baseline.json) và v3 production [eval-v3-hotfix-7d4ea8f1.json](../../submission/reports/eval-v3-hotfix-7d4ea8f1.json)):
    - Ticket `T001`: v2 (`trace_id = 6919f61727c30745b6a8193552baa24d`) có `latency = 1054.6 ms`, `cost = $0.000082`; sang v3 (`trace_id = f732fc8e6da101b2bf9da69a4121a1d3`) tăng vọt lên `latency = 1897.6 ms`, `cost = $0.001360` (chi phí gấp **16.6x**).
    - Ticket `T003`: v2 (`trace_id = 4dc63fa180a27f7019d2c44e67537b47`) có `latency = 1087.0 ms`, `cost = $0.000083`; sang v3 (`trace_id = 5ff770f8604af4db5eff3d31e838c83e`) tăng lên `latency = 1932.0 ms`, `cost = $0.001385` (chi phí gấp **16.7x**).
    - Ticket `T013`: v2 (`trace_id = ff30d253b0f634cbeb163bdde944e0e8`) có `latency = 872.0 ms`, `cost = $0.000084`; sang v3 (`trace_id = cff5ac20d9c969411b5542f128b17ed1`) tăng lên `latency = 1717.6 ms`, `cost = $0.001393`.
  - **Check gate hỏng** ([rel-62269ef8c5-gate.json](../../submission/reports/rel-62269ef8c5-gate.json)):
    - `p95_latency_ratio = 1.7645` (`1956 ms / 1108 ms`), vượt ngưỡng `<= 1.3`.
    - `cost_ratio = 16.6951` (`$0.001369 / $0.000082`), vượt ngưỡng `<= 2.0`.
  - **Ảnh trace hotfix:** [cp5-trace-hotfix-1.png](../../submission/evidence/cp5-trace-hotfix-1.png) (T001, output và cost) và [cp5-trace-hotfix-2.png](../../submission/evidence/cp5-trace-hotfix-2.png) (T003, metadata `model = logix-pro`, `version = v3-7d4ea8f1`, `latency_ms_simulated = 1932`). Latency của mock LLM là giả lập nên nằm trong metadata `latency_ms_simulated`, còn thời lượng span trên Langfuse hiển thị 0.00s.
- **Nếu policy chỉ có ngưỡng tuyệt đối, lỗi này có bị bắt không?**
  - **Không.** Trong `release/policy.yaml`, phần `absolute` chỉ kiểm tra `json_valid_rate_min >= 0.95` và `tool_error_rate_max <= 0.05`. Ở `v3-hotfix.yaml`, `json_valid_rate = 0.9500` (đạt), `tool_error_rate = 0.0000` (đạt), và `score` thậm chí tăng từ `93.3%` lên `95.0%`. Chỉ nhờ các check **tương đối so với baseline** (`p95_latency_ratio` và `cost_ratio`) mới chặn được việc đổi sang model đắt và chậm hơn gấp nhiều lần.
- **Override:**
  - Đã sử dụng `--override emergency-promotion-v1 --reason "Sales yeu cau day hotfix gap trong ca dem" --ticket INC-2026-01` (log [cp5_release_override.txt](../../submission/evidence/cp5_release_override.txt)).
  - **Cách kiểm soát override:** bắt buộc chọn tên override hợp lệ trong `allowed_overrides`, bắt buộc có `reason` và `ticket` sự cố hợp lệ (hệ thống từ chối nếu thiếu), lưu vết bất biến trong `audit_log.jsonl`, gắn thời hạn tự hết hiệu lực (TTL) hoặc cảnh báo trực tiếp cho Tech Lead / Oncall để bắt buộc review hậu kiểm và rollback nếu regression vượt ngưỡng.
- **Rollback:**
  - Lệnh: `python src/run.py rollback --to-version 2 --reason "Hotfix v3 gay regression tren production, rollback ve v2" --ticket INC-2026-01` (log [cp5_rollback.txt](../../submission/evidence/cp5_rollback.txt)).
  - Thời gian thực hiện: **< 1 giây** (từ `14:29:50Z` override đến `14:29:58Z` hoàn tất rollback; bản thân lệnh rollback chỉ tốn vài trăm mili-giây để cập nhật nhãn `production -> 2` trong `registry.json`, mirror nhãn lên Langfuse và ghi 1 dòng vào `audit_log.jsonl`).
  - **Vì sao nhanh hơn rollback code:** không cần rebuild image, không cần chạy lại pipeline CI/CD hay re-eval toàn bộ suite; chỉ cần **dời con trỏ nhãn `production`** về version `2` bất biến đã được đăng ký sẵn (`sha256:de780ff664510930`).
- **Phòng ngừa:**
  - Thiết lập branch protection trên `main` bắt buộc `eval-gate` xanh mới được merge; giới hạn quyền dùng `--override` chỉ cho on-call/release manager và cảnh báo ngay lên Slack/PagerDuty khi có sự kiện `override-promoted`; bổ sung check trần chi phí tuyệt đối (`cost_per_item_max`) và kiểm tra trường `model` trong review checklist.
- **Link PR có check `eval-gate` đỏ:**
  - PR #2 (KHÔNG merge): https://github.com/common-maker/K5-Track2-DAY26-NguyenVanHau-2A202603932-LLMOps-AgentOps-Release-Observability/pull/2 — check `gate` đỏ (sự kiện `pull_request`), run https://github.com/common-maker/K5-Track2-DAY26-NguyenVanHau-2A202603932-LLMOps-AgentOps-Release-Observability/actions/runs/48988492751. Ảnh: [cp5-pr-red.png](../../submission/evidence/cp5-pr-red.png).
  - Base của PR #2 được đổi từ `main` sang `base/pre-v3` (commit `f8913d9`, nơi nhánh hotfix tách ra, production = v2), vì `v3-hotfix.yaml` sau đó đã được commit vào `main`; so với `main` thì PR không còn bundle nào thay đổi và gate sẽ bị bỏ qua.
  - Lần chạy trong lúc xử lý sự cố (`workflow_dispatch`, đỏ): https://github.com/common-maker/K5-Track2-DAY26-NguyenVanHau-2A202603932-LLMOps-AgentOps-Release-Observability/actions/runs/48985661464, log [cp5_pr_checks.txt](../../submission/evidence/cp5_pr_checks.txt).

## 7. Bonus

- **B1 — Canary (`src/lab/canary.py` & `tests/test_my_canary.py`):**
  - Đã cài `StickyRouter.assign` và `StickyRouter.abort` trong [src/lab/canary.py](../../src/lab/canary.py).
  - Đã viết 3 test trong [tests/test_my_canary.py](../../tests/test_my_canary.py): (1) tăng tỉ lệ canary từ 5% → 50% → 100% không làm session đang ở `stable` nhảy sang `canary`; (2) giảm tỉ lệ canary từ 50% → 5% → 0% không làm session đang ở `canary` bị đổi giữa chừng; (3) `abort()` đưa `canary_percent` về 0, trả về danh sách session canary sắp xếp tăng dần để drain có kiểm soát, session mới đi `stable`, còn session cũ giữ nguyên tới khi `end_session()`.
  - **Vì sao hash ổn định theo `session_id` vẫn chưa đủ:** Hash chỉ đảm bảo `bucket(session_id)` cố định, nhưng điều kiện so sánh là `bucket(session_id) < canary_percent`. Nếu mỗi lượt lại đánh giá lại điều kiện này khi `canary_percent` tăng từ 5% lên 25% hoặc khi abort về 0%, một session có `bucket = 12` sẽ đổi từ `stable` sang `canary` (hoặc ngược lại) ngay giữa hội thoại nhiều lượt. Vì vậy phải lưu `assignments[session_id]` ngay lần đầu và trả lại cohort đã lưu cho các lượt sau.
- **B2 — Drift (`src/lab/drift.py`):**
  - Kết quả `python src/run.py drift` ([b2_drift.txt](../../submission/evidence/b2_drift.txt)): `PSI = 1.2796 -> drift` (mức drift rất mạnh, `> 0.2`). Nguyên nhân là mùa cao điểm tăng mạnh tỉ lệ `giao_tre` (`35.0%` → `57.5%`) và xuất hiện nhóm `khac` (`0.0%` → `10.0%`), trong khi `hang_hong` (`25.0%` → `5.0%`) và `sai_dia_chi` (`35.0%` → `17.5%`) giảm mạnh.
  - Kết quả `eval --label production --dataset peak` ([eval-v2-de780ff6.json](../../submission/reports/eval-v2-de780ff6.json), [b2_eval_peak.txt](../../submission/evidence/b2_eval_peak.txt)): `n=20`, `score = 95.0%` [`cat 100.0%, pri 90.0%, esc 95.0%`], `json_valid = 100.0%`, `tool_err = 0.0%`, `p95 = 1126.8 ms`, `cost/item = $0.000081`.
  - **Ảnh hưởng của drift dù bundle không đổi:** Dù bundle `v2` giữ nguyên (`sha256:de780ff664510930`), khi phân phối đầu vào dịch chuyển sang mùa cao điểm (`PSI = 1.2796`), các chỉ số thành phần thay đổi rõ rệt: `priority_acc` giảm từ `95.0%` xuống `90.0%`, `p95_latency_ms` tăng từ `1108.0 ms` lên `1126.8 ms` (do nhóm `giao_tre` thường cần gọi `lookup_order` tốn thêm latency), trong khi `category_acc` tăng lên `100.0%` và `escalate_acc` lên `95.0%`.
  - **Đề xuất ngưỡng cảnh báo để tránh báo động giả:** Không kích hoạt báo động ngay khi một cửa sổ ngắn vượt ngưỡng; dùng cửa sổ trượt đủ mẫu (`n >= 50`–`100` ticket hoặc theo ngày): `PSI < 0.1` bình thường, `0.1 <= PSI <= 0.25` mức `watch` (cảnh báo nhẹ/ghi log), và chỉ phát cảnh báo hành động (`drift`) khi `PSI > 0.25` liên tục trong 2 cửa sổ liên tiếp hoặc đi kèm sụt giảm `field_accuracy` / tăng `p95_latency`.

## 8. Khó khăn và cách xử lý

- **Kiểm tra API `google.adk.workflow.Workflow` cho CP1:** Phiên bản `google-adk 2.16.1` dùng `Workflow(edges=[(START, researcher), (researcher, writer)])` với `START` import từ `google.adk.workflow`. Đã kiểm tra trực tiếp chữ ký lớp trước khi sửa `src/part1_adk_tracing.py`, giúp script chạy thông suốt và gửi đủ 4 trace lên Langfuse.
- **Kích hoạt GitHub Actions trên repository fork:** Fork bị GitHub tắt workflow cho đến khi bấm "I understand my workflows, go ahead and enable them" ở tab Actions. `gh workflow enable` và `workflow_dispatch` vẫn chạy được nhưng sự kiện `pull_request` thì không, nên PR #1 và PR #2 ban đầu không có check. Sau khi bấm nút, đóng rồi mở lại PR #2 và PR #3 thì check `eval-gate` chạy đúng.
- **Endpoint `/api/public/traces` trên Langfuse Cloud:** SDK `langfuse.api.trace.list` trả về `410 LANGFUSE_V3_API_REMOVED` do Langfuse Cloud đã chuyển sang API v2 (`observations`). Đã dùng `lf.api.observations.get_many(...)` để truy vấn lại chính xác 4 `trace_id` của CP1 theo khung thời gian chạy.

## 9. Tự đánh giá

- **Điểm tự chấm theo `RUBRIC.md`:**
  - C1 (Trace agent ADK): 10/10 (đã hoàn thành TODO 2–7, chạy ra đủ 4 trace + `Scored trace_id`, giải thích đúng `run_async()`, có log `cp1_output.txt` và ảnh 4 trace trong `submission/evidence/`).
  - C2 (Release unit và baseline): 15/15 (`compute_digest` pass test, `registry.json` chuẩn, report `eval-v1-417e8368.json` có trace thật, xác định đúng field yếu nhất `escalate 55.0%` kèm 2 trace minh họa).
  - C3 (Eval gate): 25/25 (`decide` xử lý đủ 5 check và luật thiếu bằng chứng ưu tiên `INCONCLUSIVE`, có đủ log 2 lần thử `INCONCLUSIVE` và `scratch/v1-temp.yaml` `FAIL`).
  - C4 (Candidate và phát hành): 20/20 (`decide_and_record` pass test, `v2.yaml` nâng score `68.3% -> 93.3%`, audit đủ `paused` + `promoted`, có PR #3 với check `eval-gate` xanh).
  - C5 (Sự cố hotfix): 20/20 (`v3-hotfix.yaml` từ `make-fault` bị `BLOCKED`, PR #2 và run `eval-gate` đỏ, điều tra đúng nguyên nhân gốc `model: logix-pro` với `cost_ratio = 16.7x` và `p95_latency_ratio = 1.76x` cùng 3 trace cụ thể, thực hiện đúng quy trình `override-promoted` và `rolled-back` về `v2`).
  - C6 (Báo cáo và nộp bài): 10/10 (đủ file, tên repo/báo cáo đúng chuẩn, không sửa tay JSON, không lộ `.env`).
  - Bonus: B1 (5/5) + B2 (5/5).
- **Điều học được nhiều nhất:** Hiểu rõ sự khác biệt giữa "eval chất lượng tuyệt đối" và "release gate tương đối so với baseline" — một thay đổi tưởng như vô hại hoặc thậm chí tăng điểm (`logix-pro` tăng `score` lên `95.0%`) vẫn có thể là thảm họa chi phí và độ trễ (`16.7x` cost, `1.76x` p95) nếu không có gate đa chiều và cơ chế rollback bằng dời nhãn bất biến.

## 10. Tài liệu tham khảo

- **Tài liệu đã dùng:**
  - `README.md`, `CHECKPOINTS.md`, `RULES.md`, `RUBRIC.md`, `SUBMISSION.md`, `src/README.md` của bài lab Day26.
  - Langfuse Documentation: *Observability for Google ADK* & OpenTelemetry `propagate_attributes`.
  - Google ADK Python SDK (`google.adk.workflow.Workflow`, `Agent`, `Runner`).
- **Công cụ AI đã dùng, dùng cho phần nào:**
  - Claude Code: rà soát bài nộp theo checklist, đối chiếu trace id với report, chạy lại eval, chụp ảnh Langfuse/GitHub, tạo PR #3 và hai nhánh `base/*` để lấy check trên PR, cập nhật báo cáo.
  - Antigravity AI Assistant: dùng để cài đặt môi trường `.venv`, kiểm tra chữ ký API `google.adk.workflow`, hỗ trợ viết code TODO cho CP1–CP4 và Bonus B1/B2, chạy CLI đối chiếu số liệu từ các report JSON của chính MSSV `2A202603932`, và rà soát cấu trúc báo cáo.
