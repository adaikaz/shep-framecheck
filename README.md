# SHEP FrameCheck

Check a local recording for gaps in its frame timestamps. Useful when testing
a fixed-rate recorder or comparing a video before and after transcoding.

## Desktop and batch mode

Download the [latest release](https://github.com/adaikaz/shep-framecheck/releases/latest)
and extract the source archive. Install Python 3.10+ and FFmpeg with ffprobe on
PATH. The desktop also needs Tkinter. On Ubuntu install python3-tk and ffmpeg.
Open a terminal in the extracted directory.

```sh
python3 studio.py
```

Set the expected FPS, click **Select & scan** and select one or more local
recordings with the same target rate. Select a result to see up to 20 gaps.
Bar height represents estimated missing frames. Labels show seconds after
the start timestamp origin or gap numbers when space is limited.
Export JSON saves all file summaries, including filenames, for local review.

For unattended checks, pass files on the command line. No display is required.

```sh
python3 studio.py --fps 25 first.mp4 second.mkv > batch.json
```

Each input produces one row in order. An unreadable file produces an Error
row and processing continues. Exit status is the highest severity in the
batch (OK 0, Review 1, Error 2). Check filenames before sharing reports.

## Single-file CLI

Install Python 3.10+ and FFmpeg with ffprobe available on PATH.
No Python packages or network services are required.

```sh
python3 framecheck.py clip.mp4 --fps 25
python3 framecheck.py clip.mov --fps 30000/1001 > report.json
python3 -m unittest -v
```

Use the target recording rate. A measured average may already include gaps.
The test suite generates two tiny videos locally when FFmpeg is installed.

## Reading the JSON

At 25 fps, timestamps of 0.00, 0.04 and 0.16 seconds leave two expected
positions empty (0.08 and 0.12). The report counts one gap and two estimated
missing frames. The first 20 gaps include the preceding timestamp and duration.

The scanner streams best-effort timestamps from the first video stream.
Intervals of at least 1.5 frame periods count as gaps. The estimate rounds
each interval to the nearest whole period (ties up), then subtracts one.
Repeated or backward timestamps increment non_increasing. N/A entries
increment unknown_timestamps and break the sequence.

| Exit | Meaning |
|---|---|
| 0 | No timing anomaly detected |
| 1 | Gap, missing timestamp or non-increasing timestamp |
| 2 | Invalid input, probe failure or insufficient timestamps |

## Limits

Use trusted local recordings with a known fixed frame rate. Intentional pauses,
variable frame rates and timestamp jumps can look like missing frames.
A recorder can also conceal losses by repeating frames or rewriting timestamps.
This tool cannot measure playback drops, infer the cause of a gap, or detect
losses before the first timestamp or after the last. Inspect ffprobe errors
on stderr separately. Scanning decodes the video and can take time.

## Pilot feedback

[Open an issue](https://github.com/adaikaz/shep-framecheck/issues/new)
if a recording gives unexpected results. Include OS, Python and ffprobe
versions, codec, target FPS, expected vs observed gap counts and whether
you used the desktop or CLI. A synthetic example is ideal. Do not upload
private recordings, credentials or identifiable data.

## Contributing

Include the expected frame rate, tool versions and a minimal synthetic
reproduction. Remove private file paths and avoid posting surveillance footage.
