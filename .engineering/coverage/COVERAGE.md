# What other local AI programs can do, and what of it DENBOX AI can

Written by `audit.py` from the files beside it; do not edit it by hand. The rows of the others come from reading their source at one commit. That is what they say, not something that was tried here.
A row counts as *verified* only if every row of ours that it names is. “Does not apply” is counted, too, and each has its reason in `map.tsv`.

## In numbers

| | verified | partial | implemented | untested | unbuilt | blocked | unavailable | all |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Features of the others, on the Mac | 198 | 499 | 0 | 11 | 445 | 0 | 121 | 1274 |
| Features of the others, on Windows | 0 | 71 | 0 | 0 | 1082 | 0 | 121 | 1274 |
| Features of DENBOX AI, on the Mac | 66 | 53 | 1 | 1 | 1 | 0 | 0 | 122 |
| Features of DENBOX AI, on Windows | 0 | 52 | 0 | 8 | 60 | 0 | 2 | 122 |

Mac: DENBOX AI 0.23.0, made from commit `c992a2a391a6`. Windows: 0.2.0, commit `4892f386dd37`.

## Where the rows come from

| Source | Read at | Licence | Rows | has it | has a part | missing | does not apply |
|---|---|---|---:|---:|---:|---:|---:|
| ollama | v0.40.26 `e26e8ad74e54` | MIT | 268 | 86 | 60 | 84 | 38 |
| lms | @Release-57 `43d4b2680e3c` | MIT | 54 | 19 | 7 | 9 | 19 |
| lmstudio-js | release-57-86de38a `86de38a9a522` | MIT | 40 | 5 | 21 | 4 | 10 |
| llamacpp | v1.2.0 `7b923e60af99` | MIT | 151 | 17 | 60 | 53 | 21 |
| omlx | v0.8.9 `7053ba8ec993` | Apache-2.0 | 316 | 59 | 95 | 151 | 11 |
| vmlx | v1.6.106 `b66c4ea73866` | Apache-2.0 with an additional usage restriction in NOTICE | 200 | 75 | 61 | 59 | 5 |
| mlxstudio | v1.6.106 `39fc3be024c7` | none in the repository (README badge: Apache-2.0) | 4 | 0 | 0 | 1 | 3 |
| mlx-lm | v0.32.2 `93e6d4a6447b` | MIT | 41 | 18 | 8 | 11 | 4 |
| mlx-vlm | v0.8.6 `aaa362c09f28` | MIT | 102 | 7 | 47 | 47 | 1 |
| mlx-audio | v0.6.13 `5dbdf617b5d1` | MIT | 29 | 0 | 19 | 8 | 2 |
| mflux | v.0.25.0 `eeb5c9f23fff` | MIT | 8 | 0 | 2 | 5 | 1 |
| mlx-video | no release `87db56a51758` | MIT | 6 | 0 | 5 | 0 | 1 |
| ltx-2-mlx | v0.19.2 `5919c258a835` | MIT | 8 | 0 | 7 | 0 | 1 |
| sd-cpp | master-1352-400a530 `400a53052b71` | MIT | 8 | 0 | 8 | 0 | 0 |
| whisper-cpp | v1.9.6 `96ec4d9823e9` | MIT | 8 | 0 | 7 | 0 | 1 |
| sherpa-onnx | v2.0.4 `4d40f91e0dde` | Apache-2.0 | 8 | 0 | 4 | 3 | 1 |
| stable-audio-3 | no release `4007b6f2987b` | MIT (code); Stability AI Community License (model weights) | 7 | 0 | 5 | 0 | 2 |
| comfyui | v0.50.0 `908b255d8482` | GPL-3.0 | 8 | 0 | 0 | 8 | 0 |
| mcp | 2026-07-28 `5f5440bb26a6` | MIT, moving to Apache-2.0; documentation CC-BY-4.0 | 8 | 0 | 6 | 2 | 0 |

## What is missing, and what comes next

| Rows | Example | What comes next |
|---:|---|---|
| 55 | omlx cluster status, omlx cluster worker-smoke, omlx cluster collective-smoke | Several computers. Nothing is offered until two real ones are paired and tested |
| 33 | mlx_vlm convert, mlx_vlm decide, mlx_vlm chat_ui | open |
| 31 | ollama launch claude-desktop (alias: claude-app), ollama launch cline, ollama launch codex | Next: show the exact settings of each program first, write them only after a yes, and take them back |
| 30 | --batch-size/-b, --ubatch-size/-ub, --device/-dev, --list-devices, --fit/-fit, --fit-target, --fit-ctx | Fine settings of the engine. Next: only those with a measured gain |
| 30 | GET /admin/api/grammar/parsers, GET /admin/api/models/{model_id}/moe-offload-fit, POST /admin/api/models/{model_id}/import-mtplx | Fine settings and ways to be faster. Next: only those with a measured gain |
| 26 | vmlx serve: batching, vmlx serve: prefix cache, vmlx serve: recurrent state cache | open |
| 19 | GET /admin/api/claude-desktop/status, POST /admin/api/claude-desktop/configure, POST /admin/api/claude-desktop/restore | As with Ollama: settings of other programs, shown before they are written |
| 16 | POST /admin/api/ssd-cache/clear, POST /admin/api/hot-cache/clear, POST /admin/api/cache/probe | Caches and several answers at once. Next: keep the read part of a conversation |
| 14 | /reviewer (agent chat), /compact (agent chat), /think (agent chat) | The agent works in the app only; none in the terminal |
| 14 | GET /admin/api/oq/models, GET /admin/api/oq/estimate, POST /admin/api/oq/start | Making smaller versions of a model. Next: with the MLX tools, into a new folder, never uploaded |
| 14 | GET /internal/distributed/identity, GET /v1/cluster, GET /v1/cluster/nodes | Several computers |
| 13 | POST /api/create, POST /api/blobs/:digest, HEAD /api/blobs/:digest | A preset cannot be made over the API: a key is for answers |
| 11 | OLLAMA_FLASH_ATTENTION, OLLAMA_KV_CACHE_TYPE, OLLAMA_KV_CACHE_DISK_TTL | Caches between answers. Next: keep the read part of a conversation while its model is loaded |
| 11 | POST /infill, POST /rerank, POST /reranking | Next: rerank and infill |
| 11 | mlx_lm.convert, mlx_lm.cache_prompt, mlx_lm.awq | open |
| 11 | mlx_audio.convert, mlx_audio.v2a.generate, mlx_audio.server --max-loaded-models | open |
| 10 | GET /admin/api/ms/status, POST /admin/api/ms/download, GET /admin/api/ms/tasks | Another source of models |
| 9 | lms link enable, lms link disable, lms link status | Several computers. Nothing is offered until two real ones are paired and tested |
| 9 | POST /v1/audio/transcriptions, POST /audio/transcriptions, POST /tts | open |
| 8 | vmlx serve: distributed, vmlx-worker, GET /v1/cluster/status | Several computers |
| 8 | Session: server, Session: concurrent processing, Session: prefix cache | Next: only settings with a measured gain |
| 8 | POST /prompt, GET /prompt, GET and POST /queue, WS /ws, GET /api/jobs, GET /api/jobs/{job_id}, POST /api/jobs/{job_id}/cancel, POST /api/jobs/cancel, GET and POST /history, GET /history/{prompt_id} | Steps connected in a graph. Next: an approved connection to a ComfyUI of the owner, never its code |
| 6 | vmlx convert, vmlx calibrate, vmlx audit-int8 | Making smaller versions of a model |
| 5 | POST /v1/rerank, POST /v1/systemone, POST /v1/decisions | Next: rerank |
| 5 | mflux-train, mflux-upscale-controlnet, mflux-upscale-seedvr2, mflux-concept, mflux-concept-from-image | Masks, larger pictures, own styles |
| 4 | POST /v1/audio/transcriptions, POST /v1/audio/translations, POST /v1/audio/speech | Speech is in the app only, with the owner's own engine |
| 4 | Codex CLI, Hermes, OpenCode | As with Ollama |
| 4 | insert_text, read_video, count_tokens | open |
| 3 | OLLAMA_MAX_LOADED_MODELS, OLLAMA_NUM_PARALLEL, Several models and requests at once | One engine at a time, others wait in order. Next: measure first whether two at once are worth their memory |
| 3 | HTTP_PROXY, HTTPS_PROXY, NO_PROXY | Next: show which proxy of macOS a download uses |
| 2 | POST /v1/systemone, Decision questions from the terminal | Models that decide instead of write |
| 2 | Auto-download updates, Update check | Updates are by hand. A check for updates needs a signed release first |
| 2 | lms load speculative decoding flags, unstable_preloadDraftModel() | Second small model that guesses ahead. Next: measure on the built-in engines |
| 2 | applyPromptTemplate(), client.decision | open |
| 2 | --split-mode/-sm, --tensor-split/-ts, --main-gpu/-mg, --rpc | Several computers or graphics cards |
| 2 | GET /admin/api/update-check, Update channel | open |
| 2 | Update check, latest.json | open |
| 2 | Elicitation and multi round-trip requests, Tasks extension | open |
| 1 | POST /v1/responses/compact | Shortening a conversation |
| 1 | --video-fps, --video-timestamp-interval, --video-ffmpeg-dir | open |
| 1 | Interface languages | English only |
| 1 | Chat import | Chats of other programs |

## What does not apply

| Rows | Example | Why |
|---:|---|---|
| 13 | ollama push MODEL, ollama signin (hidden alias command: login), ollama signout (hidden alias command: logout) | Account and hosted service of Ollama. DENBOX has no accounts |
| 11 | ollama runner, ollama gpu-discover, ANY /api/codex/*path | Inner working of Ollama, not a feature of its user |
| 10 | OLLAMA_IGPU_ENABLE, OLLAMA_SCHED_SPREAD, CUDA_VISIBLE_DEVICES | Graphics cards that no Mac with Apple silicon has. On the list for Windows as own rows |
| 2 | OLLAMA_NOHISTORY, OLLAMA_EDITOR | The terminal of DENBOX keeps no history and opens no editor |
| 1 | Windows tray menu | Windows only; on its list |
| 1 | Start at login | On purpose: nothing of DENBOX starts by itself |
| 19 | lms clone <artifact> [path], lms push, lms dev | Account, hub and inner parts of LM Studio |
| 10 | lms runtime ls, lms runtime select [alias], lms runtime remove <name> | The engines belong to the app, are checked with it and are not exchanged one by one |
| 18 | GET /cors-proxy, POST /cors-proxy, GET /tools | On purpose: a request to the API never gets tools, files or programs |
| 3 | --api-prefix, --cors-origins, --cors-methods, --cors-headers, --cors-credentials, --ssl-key-file, --ssl-cert-file | This Mac only, and no website: neither is needed, and a wrong value would open it |
| 2 | network.*, tls.* | This Mac only |
| 9 | GET /admin/api/transformers-runtime, POST /admin/api/transformers-runtime/download, DELETE /admin/api/transformers-runtime | On purpose: no program code that comes with a model, and no engine parts fetched later |
| 3 | run_applescript, clipboard_read, clipboard_write | On purpose: no script for other apps and no clipboard for a model |
| 16 | Minimum macOS 14.5, NOTICE usage restriction, vMLX desktop installer | A requirement or a condition of that project, not a feature |
| 2 | mlx_lm.share, mlx_lm.upload | Uploading to others is not a part of a private app |
| 1 | Large | Hosted only |

## What DENBOX AI can do

| ID | Feature | Mac | Windows | Limits |
|---|---|---|---|---|
| `mac.engine_mlx` | Built-in MLX engine | verified | unavailable | A type being accepted does not mean it was ever run. With this version only Qwen3-VL-4B and the weights of Qwen3-0.6B packed for MLX were run; other families, gpt-oss and Gemma 4 were not. Models with repository code, pickle weights or gated access are refused. The model is loaded anew for each answer. |
| `mac.engine_gguf` | Built-in GGUF engine (llama.cpp) | partial | partial | Mac: one real small model only (Qwen3-0.6B, with the publisher's build). Up to 32,768 tokens. One request at a time; nobody else can use the server. Windows: processor only, three listed Qwen3 files, 4,096 tokens. |
| `mac.gguf_pictures` | Pictures with a GGUF model | partial | unbuilt | Never tried with a real GGUF picture model. Only the kinds qwen2vl, qwen3vl, qwen3vlmoe, qwen35, gemma3, gemma4, llama4 are paired; LLaVA, SmolVLM, InternVL and Pixtral are refused. |
| `mac.vision` | Asking about pictures (vision) | verified | unbuilt | The model sees a picture only with the message it was sent with. Real photos, handwriting and crowded charts were not tried. No drawing or marking on the picture. |
| `mac.hub_search` | Model catalogue: search Hugging Face | partial | partial | Only huggingface.co. Most filters look at the loaded pages only. Tested against a stand-in. Windows: GGUF only, and what is found cannot be downloaded. |
| `mac.hub_download` | Verified model download with pause and resume | partial | partial | One download at a time. Gated models are never supported, also with a token. GGUF variants were never downloaded from the real site. No queue, no other source, no choice of the folder for models. |
| `mac.hub_variants` | Choice of GGUF variant (quantization) | partial | unbuilt | Choice of ready-made variants only. Estimates before the download. Stand-in for Hugging Face. |
| `mac.first_start` | First start: the first message gets a model | partial | partial | Mac: two models can come by themselves (Qwen3-VL-4B, Qwen3-1.7B); never seen on 8 or 16 GB. Windows: Qwen3 0.6B, 1.7B or 4B. |
| `mac.metered` | Careful with a phone or limited connection | partial | partial | Never tried with a real phone or a metered connection. |
| `mac.own_model` | Use a model already on this computer | partial | partial | Mac: MLX folders and GGUF. A folder with links to another disk is refused. Windows: only a file that is byte for byte one of the three listed models. |
| `mac.doctor` | Compatibility doctor for model folders | verified | partial | Compares sizes and structure, not checksums. Refused 450 of 526 damaged GGUF files that the engine refuses. Windows: one GGUF file with its parts. |
| `mac.ability_tests` | Tests of what a model can do | verified | partial | One question for each ability (three for pictures). A pass says nothing about quality. The recommended Qwen3-VL-4B failed the control test in 25 of 25 rounds. |
| `mac.fit` | Will this model fit? Memory estimate | verified | partial | Estimates by formula, checked against single measurements on one M4 Max. A cloud answer is refused too when memory is short. |
| `mac.memory_length` | Memory for answers: length of the conversation | verified | unbuilt | Nothing longer than 32,768. Not for models in other programs. |
| `mac.keep_loaded` | Model stays in memory between answers | unbuilt | partial | Mac: not for ordinary answers, each loads the model anew (Qwen4 about 5 s, Qwen3-VL-4B about 1.2 s); only voice chat and the PerfLimiter assistant keep it. No setting for the time. Windows: goes after 5 to 30 quiet minutes or when memory is short. |
| `mac.model_choice` | Model per project, per kind of task or per message | verified | partial | The owner chooses; DENBOX does not pick by itself. Cloud, Ollama and LM Studio models cannot be set for one project. |
| `mac.ollama` | Connect Ollama | partial | partial | Never run against the real Ollama. Text only, no pictures. Cannot pull, create or delete models there. No scan for programs. |
| `mac.lmstudio` | Connect LM Studio | partial | partial | Never run against the real LM Studio. With LM Link on, a model can run on another device and DENBOX cannot notice. Context length is the one set there. |
| `mac.remote_server` | Model program on another computer | partial | unbuilt | Mock only. Over http the text is not encrypted, and the question says so. Windows refuses another computer. |
| `mac.own_omlx` | The owner's own oMLX | partial | unavailable | Only that local checkpoint, not oMLX in general and not its server. Never offered to others. May start app and web tasks untested. Not run since the work on the newest versions. |
| `mac.cloud` | Cloud models through Hugging Face | partial | partial | Never run against the real provider. Text only; never for legal cases, Knowledge, voice or agent work. One provider network only, no own keys for OpenAI, Anthropic or others. |
| `mac.bench` | Measure two models | partial | unbuilt | One fixed question. Two different real models were not measured. Not a quality ranking. |
| `mac.speed_shown` | Speed and tokens under an answer | verified | partial | Measured for one answer, no history of speeds. |
| `mac.model_delete` | Delete a model and see its size | verified | partial | No move to another disk. |
| `mac.chats` | Chats, titles, pin, archive, trash | verified | partial | No nested folders and no filter by model. |
| `mac.temporary` | Temporary chat | verified | partial | Mac: while open it is in the history file, so a Time Machine copy can hold it. Windows keeps the words in memory only. |
| `mac.branches` | Answer again, edit, versions, branches | verified | partial | Regenerate uses the model chosen now, not the one that wrote the first version. |
| `mac.stop_continue` | Stop, continue, and one waiting message | verified | partial | One waiting message at a time. "Continue" under a Knowledge answer searches for the word of the button. |
| `mac.search` | Search in chats and settings | verified | partial | By words, not by meaning. |
| `mac.projects` | Projects and chat instructions | verified | partial | A project is only a name; it has no shared files outside legal cases and Knowledge. |
| `mac.notes` | Notes for the model (memory) | verified | partial | Nothing is remembered by itself; no suggested memories, no summary of long chats. |
| `mac.compare_answers` | Answer again with another model, side by side | verified | partial | One after the other, models on this Mac only; nothing judges which is better. |
| `mac.prompts` | Prompt library with earlier versions | verified | partial | No variables; 8,000 characters each. |
| `mac.assistants` | Assistants with instructions and documents | verified | partial | No model, starter questions or picture of its own; not in chat exports; no sharing. |
| `mac.companion` | Companion Denbo with modes and moods | partial | untested | The choice by itself knows English words only. How well he stays in character depends on the model. |
| `mac.alive` | The living robot on the start page | partial | untested | Decoration. Rests with Reduce Motion and when the app is not in front. |
| `mac.danger` | Where help is, when life is in danger | verified | untested | Goes by a list of words; the words that show help are English. |
| `mac.reasoning` | Reasoning: Auto, Quick, Deep | verified | partial | Models that mark their thinking in another way than <think> were not tried; with Deep their answer may be lost. |
| `mac.rendering` | Markdown, code colours, tables, formulas | verified | partial | No charts drawn from an answer and no running of a code block in the chat. |
| `mac.export_chats` | Export and import chats | partial | partial | Assistants, characters and projects with linked documents are not in it. No import from ChatGPT, LM Studio or others. |
| `mac.read_aloud` | Read an answer aloud | partial | unbuilt | Voices of macOS only; no neural voice engine. |
| `mac.team` | Team: one model in several roles | verified | unbuilt | Two to four roles, never at the same time, never two different models. At most 9 requests, 6,000 written tokens and 15 minutes. Reads text, PDF and Office files. Whole answers were often called "a part". The reviewer is the same model as the writer. |
| `mac.compute` | Compute: resources for an answer | verified | unbuilt | No share in percent, no temperature or other sampling value (the app's own list in toolindex.py wrongly promises "how varied it writes"). Longest answer can only be made shorter: 512, 1,024 or 2,048. MLX has no threads or layers. Not for cases, voice, schedule or agent. |
| `mac.lab_examples` | Model Lab: set of examples | verified | unbuilt | Starts empty; temporary chats, legal cases and answers from files are refused. 20,000 rows and 200 sets at most. Not in a backup. |
| `mac.lab_train` | Model Lab: train a LoRA adapter | verified | unbuilt | Only qwen3, qwen2 and llama; no GGUF, no picture models, so not the model that comes by itself. LoRA only: no full training, DPO, merging or export as GGUF. Really run only with tiny test models; the use for a real model is not known. |
| `mac.lab_versions` | Model Lab: test, use, go back | verified | unbuilt | With fewer than 20 held-back examples it claims nothing about quality. Going back to an app before 0.20.0 needs "Go back" first. |
| `mac.lab_adapter` | Bring in an own LoRA adapter | verified | unbuilt | Only adapter_config.json and adapters.safetensors; no scripts, no GGUF adapters. |
| `mac.improve` | Improve this answer | verified | unbuilt | One of seven real tries followed an order hidden in the text, and its own review agreed. |
| `mac.runview` | How this answer was made | verified | unbuilt | Read only; only for the open chat. |
| `mac.toolindex` | Searchable list of what DENBOX AI can do | verified | unbuilt | It lists and opens; it runs nothing. Formats for files are not in it. |
| `mac.attach` | Attach PDF, Office, text and code | verified | partial | Mac: 18,000 characters for each document, 40,000 for a message, 50 MB, 20 scanned pages; later questions get the first 6,000 characters. Pictures inside Office files, charts and comments are not read. |
| `mac.ocr` | Text in pictures and scans | verified | partial | Letters can be wrong without notice; tables of single numbers are read poorly; macOS now and then refuses for seconds or minutes. Windows: only the languages installed there. |
| `mac.knowledge` | Knowledge: answers from own documents with sources | verified | partial | Meaning search for 20 languages in Latin letters, with a fixed model of macOS; no other embedding model and no reranking. Tried with small collections only. The check covers numbers and quotes, not meaning. Never goes to cloud, Ollama or LM Studio. Windows: words only. |
| `mac.legal` | Legal cases | verified | unbuilt | Local models only. Compares details, not meaning; a person has to read every sentence. Court decisions and statutes are not looked up. Tried once with a real small model, with mistakes. |
| `mac.law_lookup` | Look up a U.S. regulation | partial | unbuilt | U.S. federal regulations only. Names from the documents stop a search. |
| `mac.make_files` | Make documents from a chat | verified | unbuilt | At most 40 slides or about 3,000 words in one go. Instructions of an assistant and notes are not used for it. Not checked in Office. |
| `mac.pages` | Pages and small games made in a chat | verified | unbuilt | No network, no pop-up questions; quality depends on the model. One file, no server or packages. |
| `mac.files_library` | File library, versions, edit and compare | partial | unbuilt | Word, Excel, PowerPoint and PDF cannot be edited; comparing is by wording, not layout. |
| `mac.linked` | Linked documents (Make something) | partial | partial | Only a gathering with a price per person. Cost tables as CSV or TSV only. Not opened in Office. Window not used by hand on the Mac. |
| `mac.linked_export` | Save linked documents | partial | partial | Read by libraries only, never opened in Office or Keynote. No PDF on Windows. |
| `mac.scene` | 3D workspace | partial | partial | Not a CAD program and no making of 3D models by AI. Not in legal cases or temporary chats. Nobody has used it for a day's work. |
| `mac.scene_files` | 3D import and export | partial | untested | No OBJ, STL, USDZ or video file. GLB not opened in another program; file panels not pressed by a test. |
| `mac.scene_render` | Traced picture of a 3D scene | implemented | untested | No ray tracing hardware; differs from the fast picture; a finished one was not waited for in a test. |
| `mac.scene_ai` | Changes to a 3D scene suggested by the model | partial | untested | Local models only; a small model can miss what was meant. |
| `mac.make_picture` | Make a picture | partial | unbuilt | The public app does not bring or install the engine and says so. Fixed: 896 x 608, 4 steps, one picture. No choice of model, size, seed, negative prompt or LoRA. Needs 13 GB free. |
| `mac.edit_picture` | Change a picture in words | untested | unbuilt | Whole picture only: no mask, brush, outpainting or upscaling. Same optional engine. |
| `mac.make_video` | Make a short video | partial | unbuilt | Not in the public app. About 2 seconds (49 frames), 640 x 384. Needs 24 GB free. No timeline. |
| `mac.make_sound` | Make narration, a melody or a sound | partial | unbuilt | No music model: up to 96 plain tones, two-second effects. Works in the public app. |
| `mac.video_understand` | Ask about a video | partial | unbuilt | Not in the public app: no decoder and no speech engine is shipped. Short events can be missed. |
| `mac.transcribe` | Write down a recording | partial | unbuilt | Not in the public app: needs the optional Whisper engine. No names of speakers, no subtitle file. |
| `mac.voice` | Live voice chat | partial | unbuilt | Not in the public app: needs Whisper. Takes turns, cannot be interrupted by voice; ends after 5 quiet minutes. No choice of microphone. Not with cloud, Ollama or LM Studio. |
| `mac.work` | A task that DENBOX does alone | partial | unbuilt | Right in about half to two thirds of the tries with the small model. 60 steps, 20 searches, 30 minutes. Does not notice false pages reliably. Its programs were tried on macOS 27 only. |
| `mac.goals` | Check of the goal, and going on with a task | verified | unbuilt | The judge is the same model; the record outranks it. No goal that runs for days. |
| `mac.search_services` | Own web search service | partial | unbuilt | One service at a time, for tasks only. No real service was asked by a test. |
| `mac.web_search` | Search the web from a message | partial | unbuilt | No general search engine. Refused in legal cases. |
| `mac.web_page` | Read one web page | verified | unbuilt | https and public addresses only; no sign-in, no pages that need scripts. |
| `mac.browse` | Browser task with approval | verified | unbuilt | Needs a model that passed the control test; none of the recommended ones did. No cookies are kept, no frames of other sites. A false button name is not noticed. |
| `mac.computer` | Computer use in Mac apps | partial | unbuilt | Same need of the control test. Terminals, browsers, password, finance and AI apps are never available. No dragging. One monitor tried. |
| `mac.compcontrol` | DENBOX CompControl | partial | unbuilt | Only models of this Mac that passed one of two tests. The microphone is off while a task runs. No drawing. |
| `mac.agent_code` | Coding agent: Ask, Plan, Edit, Agent | partial | unbuilt | Commands run without internet. One task at a time, none without questions. A real small model did 8 of 12 small tasks. MLX text models read everything again at each step. |
| `mac.workspace` | Code workspace | verified | unbuilt | No language server, debugger, extensions or split view. |
| `mac.git` | Git in the Code workspace | verified | unbuilt | Only https or ssh; no Git LFS or hooks. Push and pull have no Stop. No pull requests. |
| `mac.terminal` | Terminal | verified | unbuilt | Closes with the app. The model never types into it. |
| `mac.mcp` | Connect tools with MCP | partial | unbuilt | Client for tools only: no resources, prompts, sampling or OAuth sign-in. Tools are not usable in ordinary chats. No real published server in the tests. DENBOX itself is no MCP server. |
| `mac.skills` | Skills | verified | unbuilt | Not used when a file is made or in legal cases. |
| `mac.plugins` | Plugins from a folder | verified | unbuilt | No catalogue, signature, hooks or agents. Two samples as source only. |
| `mac.schedule` | Scheduled tasks | verified | unbuilt | Only while the app is open; a missed one runs once later. No triggers and no chain of steps. |
| `mac.modes` | Performance modes | partial | unbuilt | The model is the same in every mode. No system setting is changed. |
| `mac.readings` | Readings of memory, heat and battery | verified | unbuilt | No graph over time, no load of the graphics chip. |
| `mac.perflimiter` | Read the memory limit of PerfLimiter | partial | partial | Reads one number, changes nothing. Tests use made-up plctl programs only. |
| `mac.assistant_link` | Models for the assistant of PerfLimiter | partial | unbuilt | A pipe for that one app only, not an interface for others. Mac 0.19.1 and later. MLX and GGUF only. |
| `mac.window` | Window, one running copy, clean end | partial | partial | One main window only. Idle use of about 4% of one core on the Mac was above the target. |
| `mac.menus` | Menus, shortcuts and command list | partial | partial | Shortcuts cannot be changed. No shortcut from other apps to ask a question. Windows: no menu bar. |
| `mac.menubar` | Entry in the menu bar or beside the clock | partial | unbuilt | Off at first; no model control and no status. None on Windows. |
| `mac.looks` | Looks, size and contrast | verified | partial | The interface is in English only. Nobody has looked at every window. |
| `mac.a11y` | Screen reader names and keyboard | partial | partial | VoiceOver itself was never listened to, and Narrator never used. |
| `mac.help` | Help without a model | verified | partial | English only; searches words. |
| `mac.install` | Installation | partial | partial | Neither is signed; Mac not notarized, Windows blocked by Smart App Control. No update from inside the app and no package manager. |
| `mac.licences` | Licences of all parts | verified | untested | Windows only says where the folder is. |
| `mac.donate` | Donation page | verified | unbuilt | Card and PayPal are built and switched off. |
| `mac.privacy_page` | Privacy page | partial | partial | No encryption by the app itself; FileVault or BitLocker has to do it. |
| `mac.outgoing` | What may leave the computer | partial | partial | No telemetry and no update check. Bundled engines of others were not measured. Secrets are found by shape only. |
| `mac.vault` | Passwords and tokens in the system store | partial | partial | Other programs of the same person can ask Windows for them. |
| `mac.sandbox` | Engines and tools in a sandbox | verified | partial | Mac: MLX, video, picture and speech engines have no sandbox. Windows: engine and file reader run in an AppContainer. |
| `mac.no_code` | No program code from a model folder | verified | partial | So some models of other programs cannot be used. |
| `mac.backup` | Backup and restore | verified | partial | Not encrypted, no schedule, no incremental copy. Models, plugins, passwords, task files and Model Lab are not in it. |
| `mac.erase` | Remove data from this computer | verified | partial | Passwords stay in the system store. |
| `mac.rescue` | Damaged chat history is put right | verified | untested | A text can stand in the wrong message. Cases and Knowledge are not repaired. Windows uses a spare copy. |
| `mac.crash` | After a crash or a forced end | verified | partial | Up to half a second of typing can be lost. A power cut was not tried. |
| `mac.diagnostics` | Diagnostics and report | verified | partial | After a dead engine it can say HEALTHY while answers fail. Nothing is sent. Windows: a few checks and the report. |
| `mac.safe_mode` | Safe mode | verified | unbuilt | Chats and the model still work there. |
| `mac.repairs` | Repairs that show first what they change | verified | unbuilt | Faults were made up. |
| `mac.upgrade` | Data of older versions, and going back | verified | partial | Before going back from 0.20.0 a trained version has to be left first. |
| `mac.api` | Local API for other programs | verified | unbuilt | No sound, video or files; embeddings only by the sentence model of macOS, for texts up to 255 tokens; tools not together with pictures or a schema, and never forced. A turn with tools comes in one piece. One answer at a time. Tools and pictures were tried with one model only, on the MLX engine; not with a real GGUF model. The example for PowerShell ran only on a Mac of GitHub. |
| `mac.cli` | Command line | verified | unbuilt | The model of the app is not chosen in the terminal, no tools there, and no models that need approval on Hugging Face. The command was tried inside a built app. launch knows Claude Code only, and was tried with -p, not as a conversation. |
| `mac.chat_agent` | Look something up from an ordinary message | partial | unbuilt | Without a search service of its own Wikipedia, Crossref and given addresses only. Never the own browser of the person. Local models only. |
| `mac.web_forms` | Fill in a web form from a message | partial | unbuilt | No passwords, cards, files or paying. No frames of other sites or drawn fields. No real form was sent. |
| `mac.secure_folder` | Secure Folder | partial | unbuilt | No provider gives references to ways of paying. Attached files are not looked through. |
| `mac.do_the_rest` | Do the rest | partial | unbuilt | Copies only; named values in documents only. |
| `mac.flight` | Flight mode | verified | unbuilt | A switch for DENBOX AI, not for the Mac. An open terminal keeps its internet until it is closed. |
| `mac.presets` | Presets of a model | verified | unbuilt | In the app they are in Preferences, Local API, and count for the command line and other programs, not for chats. Settings of an answer, not those of the engine. No template, adapter or files. |
| `mac.runs` | One record of answers | verified | unbuilt | Agent tasks, pictures, sound and video are not in it. The app shows only the last eight of other programs and the command line. |
