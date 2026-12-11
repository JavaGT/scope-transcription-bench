# Research 2026-12-11 — Apple-native + Neural Engine speech-to-text

Source: read-only research sub-agent report (no installs in that pass).
Benchmarks from this research are in README waves 11–12 (Admin) and the
Mac mini ANE stage that follows the same plan. Full detail in the
delegate report summarized here.

## Verdicts

| Option | ANE path | Headless CLI | Build | Model size | Word times | Diarization | Verdict |
|---|---|---|---|---|---|---|---|
| **SpeechAnalyzer / SpeechTranscriber** (Apple, macOS 26) | System on-device models | Yes, file mode via small Swift CLI | `swiftc` only (CLT SDK 26 works — proven on Admin M1) | en asset ~379 MB (system-managed) | Yes (`.audioTimeRange`) | **No** speaker API in SDK | **Benchmarked (Admin)** |
| **WhisperKit + SpeakerKit** (Argmax, MIT) | CoreML, `--audio-encoder-compute-units cpuAndNeuralEngine` default | Yes — `whisperkit-cli` brew (preinstalled on Mac mini, installed on Admin) | None (brew) | turbo compressed 626.7 MB; SpeakerKit 33.1 MB | Yes | Yes (`--diarization` in transcribe gives no speaker fields in report JSON; standalone `diarize` RTTM works, forced `--num-speakers` splits better) | **Benchmarked (Admin)** |
| **FluidAudio** (Apache-2.0) | Parakeet encoder on ANE via CoreML | Yes — `fluidaudiocli` in repo | SwiftPM build per machine | Ultra ~632 MB, Redux ~220 MB, diarizer ~14 MB used files | Yes (token→word timings) | **Yes** pyannote VBx offline | Build+bench queued (Mac mini stage) |
| whisper.cpp CoreML encoder | Encoder only on ANE | Only if built `-DWHISPER_COREML=1` + generated `.mlmodelc` | Source build + encoder generation | ggml model + encoder bundle | Yes | No | **Blocked**: generation needs `xcrun coremlc` (Xcode) — absent on both CLT-only Macs; brew bottle has no CoreML; prebuilt HF route gated/dead |
| ANEForge (whisper.cpp encoder) | Direct ANE dispatch | Via env vars | Python bundle export per machine/OS | per-machine bundle | Yes | No | Possible later; per-machine bundle is rig friction |
| Legacy `SFSpeechRecognizer` | On-device some locales, else Apple servers | Marginal (old examples) | `swiftc` | None | Yes | No | Skipped: 1-min server cap, throttling, Info.plist/TCC risk for bare CLIs; superseded by SpeechAnalyzer |
| Node `parakeet-coreml` | CoreML/ANE via Node | Yes (`npx`) | npm install | ~1.5 GB all models | Segments | No | Skip: duplicates FluidAudio models, no diarization |
| Moonshine CoreML (HF) | CoreML ANE | No bench CLI found (Swift app packages) | — | 137 MB | App-dependent | No | Skip for bench |
| MLX Whisper | **GPU, not ANE** | Yes | pip | MLX models | Yes | No | Already covered as GPU baseline (mlx-whisper wave) |
| Apple system Dictation | Internal | **No public API** | — | — | — | — | Cannot benchmark headlessly; SpeechTranscriber is the public approximation |

Key sources: developer.apple.com/documentation/speech (SpeechAnalyzer,
SpeechTranscriber, AssetInventory, SFSpeechRecognizer limits);
github.com/argmaxinc/argmax-oss-swift (WhisperKit/SpeakerKit);
github.com/FluidInference/FluidAudio (+ Documentation/CLI.md);
github.com/ggml-org/whisper.cpp (Core ML section);
github.com/DravenYe/swift-speech-analyzer (API-pattern reference only —
no licence file, bench harness written independently in
`tools/apple_speech_analyzer.swift`).

## Admin M1/8GB first results (2026-12-11)

- **SpeechAnalyzer:** ~1 s per 55 s clip (real-time ×50), harness CPU
  ~0.1 s / RSS ~20 MB (work happens in the system speech service on ANE —
  same wrapper caveat family as Hex), GPU 0%. WER: S03 12.8%, S02 24.0%,
  S01 dialogue 26.8%, synthetic 4.0%. Word times present.
- **WhisperKit ANE (turbo compressed):** S03 16.3% in 14 s / CPU 3.6 s /
  RSS 197 MB; S02 24.7%; S01 dialogue 28.1%.
- **WhisperKit CPU-only A/B:** S03 34 s / CPU 69 s / RSS 3.3 GB at 14.9% —
  ANE is ~2.5× faster wall, ~19× less CPU time, ~16× less RSS.
- **WhisperKit diarization:** transcribe `--diarization` emits no speaker
  fields in report JSON and one whole-file speaker in stdout; standalone
  `diarize` defaults to 1 cluster here (42.3% = majority luck on S03),
  forced `--num-speakers 3` splits sensibly (S01 70.8% accuracy — beats
  Senko there; S02 53.8%; S03 38.5%; synthetic 83.3% forced-3 mismatch).
- **FluidAudio** on Mac mini and **WhisperKit/SpeechAnalyzer on Mac mini**
  are the follow-on stage (same adapters, M4/16GB numbers).

## Cannot be benchmarked headlessly

- **FluidAudio build rig note (Admin, 2026-12-11):** SwiftPM’s artifact
  downloader hangs on this Mac (the 94 MB NemoTextProcessing xcframework;
  curl fetches it in seconds, checksum `fdfebc5c…` matches upstream).
  Workaround used: download the zip with curl, unzip to
  `~/Development/FluidAudio/Vendor/`, point both manifests’
  `binaryTarget` at the local path, build with default traits
  (`--traits Diarizer` alone breaks an upstream TTS command). Build
  succeeded in ~200 s incremental. Reapply if the clone is ever rebuilt.

System Dictation (no API); legacy recognizer server path beyond 60 s
clips; SpeechAnalyzer microphone mode (permission/live source — file
mode is the headless equivalent); whisper.cpp CoreML encoder
*generation* on CLT-only machines (running a pre-generated encoder would
be fine if one could be obtained).
