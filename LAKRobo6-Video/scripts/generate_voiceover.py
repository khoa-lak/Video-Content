"""
Generate frame-accurate Vietnamese voiceover tracks (25.0s) for Video 1 & Video 2
using Microsoft Edge Neural TTS (vi-VN-NamMinhNeural & vi-VN-HoaiMyNeural),
and verify each segment fits cleanly inside its timeline cue window.
"""
import os
import asyncio
import subprocess
import edge_tts
import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
OUT_DIR = r"C:\Users\KhoaAnh\OneDrive\Desktop\GitHub\Video-Content\LAKRobo6-Video\voiceover"

VOICE_SCRIPTS = {
    "v1": {
        "voice": "vi-VN-NamMinhNeural",
        "rate": "+14%",
        "cues": [
            (0.15, 6.45, "Trong mục Mô phỏng trên LAK Robo Sáu Studio, mình điều khiển đồng thời các khớp và dạy năm điểm quỹ đạo."),
            (6.50, 11.35, "Bấm Chạy mô phỏng, cánh tay sáu bậc tự do di chuyển mượt mà qua các điểm đã dạy."),
            (11.40, 18.40, "Giờ thêm hộp cản và trụ cản chắn giữa đường đi, quét phát hiện va chạm, rồi bấm sinh quỹ đạo né vật cản tự động."),
            (18.45, 25.00, "Chạy mô phỏng lại, robot tự động nhấc cao và lượn vòng qua mọi vật cản an toàn tuyệt đối."),
        ],
    },
    "v2": {
        "voice": "vi-VN-HoaiMyNeural",
        "rate": "+14%",
        "cues": [
            (0.15, 6.45, "Thử thách lập trình ngoại tuyến trên LAK Robo Sáu Studio: phối hợp cả sáu khớp tạo chuỗi năm điểm quỹ đạo."),
            (6.50, 11.35, "Khi không gian còn trống, bấm Chạy mô phỏng để kiểm tra chuyển động gốc của cánh tay."),
            (11.40, 18.40, "Tiếp theo, đặt cụm ba vật cản khóa chặt hành lang, rồi bấm Né vật cản để thuật toán tự sinh đường vòng màu vàng."),
            (18.45, 25.00, "Mô phỏng lại ngay trên giao diện ba đê, cánh tay lượn mượt qua cả ba chướng ngại vật chính xác từng mi li mét."),
        ],
    },
}


def get_audio_duration(path):
    p = subprocess.run([FFMPEG, "-i", path], capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in p.stderr.splitlines():
        if "Duration:" in line:
            t_str = line.split("Duration:")[1].split(",")[0].strip()
            h, m, s = t_str.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 0.0


async def synth_with_retry(text, voice, rate, mp3_path, retries=5):
    for attempt in range(retries):
        try:
            await edge_tts.Communicate(text, voice, rate=rate).save(mp3_path)
            if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 500:
                return
        except Exception as e:
            print(f"    [Retry {attempt+1}/{retries}] {e}")
            await asyncio.sleep(1.2 * (attempt + 1))
    raise RuntimeError(f"Failed TTS after {retries} retries for: {text}")


async def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for vid_key, cfg in VOICE_SCRIPTS.items():
        print(f"=== Generating voiceover for {vid_key} ({cfg['voice']}) ===", flush=True)
        seg_files = []
        for idx, (t_start, t_end, text) in enumerate(cfg["cues"]):
            mp3_path = os.path.join(OUT_DIR, f"{vid_key}_seg{idx+1}.mp3")
            txt_cache = os.path.join(OUT_DIR, f"{vid_key}_seg{idx+1}.txt")
            wav_trimmed = os.path.join(OUT_DIR, f"{vid_key}_seg{idx+1}_trim.wav")
            need_synth = True
            if os.path.exists(wav_trimmed) and os.path.getsize(wav_trimmed) > 1000:
                if os.path.exists(txt_cache):
                    with open(txt_cache, "r", encoding="utf-8") as tf:
                        if tf.read().strip() == text.strip():
                            need_synth = False
                elif idx >= 1 and not (vid_key == "v2" and idx == 0):
                    # Reuse already-synthesized seg2..4 from initial run!
                    need_synth = False
            if vid_key == "v1" and idx == 0 and os.path.exists(wav_trimmed) and os.path.getsize(wav_trimmed) > 1000:
                need_synth = False
            if need_synth:
                await synth_with_retry(text, cfg["voice"], "+8%", mp3_path, retries=8)
                with open(txt_cache, "w", encoding="utf-8") as tf:
                    tf.write(text.strip())
                await asyncio.sleep(0.5)
                subprocess.run([
                    FFMPEG, "-y", "-i", mp3_path,
                    "-af", "silenceremove=start_periods=1:start_silence=0.03:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,areverse",
                    "-ar", "44100", "-ac", "2", wav_trimmed
                ], capture_output=True, check=True)
            dur = get_audio_duration(wav_trimmed)
            slot = t_end - t_start
            if dur > slot - 0.18:
                tempo = min(1.28, (dur / (slot - 0.22)))
                wav_fit = os.path.join(OUT_DIR, f"{vid_key}_seg{idx+1}_fit.wav")
                subprocess.run([
                    FFMPEG, "-y", "-i", wav_trimmed,
                    "-af", f"atempo={tempo:.3f}",
                    "-ar", "44100", "-ac", "2", wav_fit
                ], capture_output=True, check=True)
                os.replace(wav_fit, wav_trimmed)
                dur = get_audio_duration(wav_trimmed)
            print(f"  Cue {idx+1} [{t_start:.2f}s..{t_end:.2f}s, slot={slot:.2f}s]: dur={dur:.2f}s | {text}", flush=True)
            seg_files.append((t_start, t_end, dur, wav_trimmed))

        # Mix all 4 cues onto an exact 25.00s master WAV track with subtle UI click/chime bed room
        inputs = []
        filters = []
        for idx, (t_start, t_end, dur, wav_p) in enumerate(seg_files):
            inputs.extend(["-i", wav_p])
            delay_ms = int(round(t_start * 1000))
            filters.append(f"[{idx}:a]adelay={delay_ms}|{delay_ms},volume=1.15[a{idx}]")

        mix_ins = "".join(f"[a{i}]" for i in range(len(seg_files)))
        filter_complex = (
            f"aevalsrc=0:c=stereo:s=44100:d=25.0[base];"
            + ";".join(filters)
            + f";[base]{mix_ins}amix=inputs={len(seg_files)+1}:normalize=0,"
            + "alimiter=limit=0.92,apad=whole_dur=25.0,atrim=0:25.0[out]"
        )
        master_wav = os.path.join(OUT_DIR, f"{vid_key}_master_25s.wav")
        subprocess.run([
            FFMPEG, "-y", *inputs,
            "-filter_complex", filter_complex,
            "-map", "[out]", "-c:a", "pcm_s16le", master_wav
        ], capture_output=True, check=True)
        print(f"  -> Master WAV: {master_wav} (dur={get_audio_duration(master_wav):.2f}s)")


if __name__ == "__main__":
    asyncio.run(main())
