// Apple SpeechAnalyzer / SpeechTranscriber file transcription harness.
// macOS 26+, Swift 6. Written from Apple's documented API flow (see
// docs/RESEARCH-APPLE-ANE-2026-12-11.md). Not derived from the DravenYe
// example code (no licence file there); API usage only.
//
// Usage: transcribe <audio-file> [--lang en-US] [--out result.json]
// Emits JSON: {text, language, segments:[{start,end,text,words:[{word,start,end}]}]}
// Word times come from the .audioTimeRange attribute on AttributedString runs.
// Prints probe info (available/supported/installed locales) to stderr.

import Foundation
import Speech
import AVFoundation

@main
struct BenchTranscriber {
    static func main() async throws {
        let args = CommandLine.arguments
        guard args.count >= 2 else {
            FileHandle.standardError.write(Data("usage: transcribe <audio> [--lang en-US] [--out file.json]\n".utf8))
            exit(2)
        }
        let audioPath = args[1]
        var lang = "en-US"
        var outPath: String? = nil
        var i = 2
        while i < args.count {
            if args[i] == "--lang", i + 1 < args.count { lang = args[i + 1]; i += 2 }
            else if args[i] == "--out", i + 1 < args.count { outPath = args[i + 1]; i += 2 }
            else { i += 1 }
        }
        let locale = Locale(identifier: lang)
        let supported = await SpeechTranscriber.supportedLocales
        let installed = await SpeechTranscriber.installedLocales
        let available = SpeechTranscriber.isAvailable
        FileHandle.standardError.write(Data("isAvailable=\(available) supported=\(supported.map { $0.identifier(.bcp47) }) installed=\(installed.map { $0.identifier(.bcp47) })\n".utf8))
        guard available else {
            FileHandle.standardError.write(Data("SpeechTranscriber not available on this machine\n".utf8))
            exit(3)
        }
        let transcriber = SpeechTranscriber(
            locale: locale,
            transcriptionOptions: [],
            reportingOptions: [],
            attributeOptions: [.audioTimeRange, .transcriptionConfidence]
        )
        // Ensure the locale asset is installed (system-managed download, first run only).
        if !installed.contains(where: { $0.identifier(.bcp47) == locale.identifier(.bcp47) }) {
            guard let request = try await AssetInventory.assetInstallationRequest(supporting: [transcriber]) else {
                FileHandle.standardError.write(Data("no asset installation request available for locale\n".utf8))
                exit(4)
            }
            FileHandle.standardError.write(Data("downloading locale asset...\n".utf8))
            try await request.downloadAndInstall()
        }

        struct Word: Encodable { var word: String; var start: Double; var end: Double }
        struct Segment: Encodable { var start: Double; var end: Double; var text: String; var words: [Word] }
        struct Output: Encodable { var text: String; var language: String; var segments: [Segment] }

        let collectTask = Task { () -> [Segment] in
            var segs: [Segment] = []
            for try await result in transcriber.results {
                var words: [Word] = []
                for run in result.text.runs {
                    let w = String(result.text[run.range].characters)
                    if let tr = run.audioTimeRange {
                        words.append(Word(word: w, start: tr.start.seconds, end: tr.end.seconds))
                    }
                }
                segs.append(Segment(
                    start: result.range.start.seconds,
                    end: result.range.end.seconds,
                    text: String(result.text.characters),
                    words: words
                ))
            }
            return segs
        }

        let audioFile = try AVAudioFile(forReading: URL(fileURLWithPath: audioPath))
        let analyzer = SpeechAnalyzer(modules: [transcriber])
        if let lastSample = try await analyzer.analyzeSequence(from: audioFile) {
            try await analyzer.finalizeAndFinish(through: lastSample)
        }
        let segments = try await collectTask.value
        let output = Output(text: segments.map(\.text).joined(), language: lang, segments: segments)
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        let data = try encoder.encode(output)
        if let outPath {
            try data.write(to: URL(fileURLWithPath: outPath))
        } else {
            FileHandle.standardOutput.write(data)
            FileHandle.standardOutput.write(Data("\n".utf8))
        }
    }
}
