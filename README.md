# TART Transient Search

Search for transients — short, bright flashes — in the live visibility stream of a
[TART radio telescope](https://tart.elec.ac.nz/). Two Docker Compose services download the data as the
telescope produces it, scan every minute for snapshots with unusually high or low total power, and keep
the raw data and an image movie for each minute that contains one.

## How it works

```text
 telescope API --> download --> /data_dir --> process --> ~/candidates/<target>/<year>/<month>/<day>/
                  service                   service      |-- <name>.hdf        raw data
                                                          `-- <name>.hdf.mp4    image movie
```

1. **Download.** The `download` service runs `tart_download_data` (from the `tart_tools` package). It polls the
   telescope API every 2 seconds and copies each new visibility file into the shared volume. One file holds one
   minute of data: 60 snapshots, one per second, each containing the complex visibility of every antenna pair.

2. **Detect.** For each new file, the `process` service reduces every snapshot to a single number, its
   *energy*: the sum of |V|² over all baselines. A snapshot is an outlier when its energy differs from the
   *median energy of the file* by more than `THRESHOLD`, as a fraction. The default `0.2` flags snapshots that
   are more than 20 % above or below the median.

3. **Keep.** If a file contains an outlier snapshot, the whole file is a candidate. The service images every
   snapshot using the gains and phase offsets stored in the file, writes the images to an MP4 movie and copies
   the raw file next to it. `/candidates` in the container is `~/candidates` on the host.

4. **Expire.** Processed files are deleted from the volume 15 minutes after their first snapshot, so the disk
   does not fill up. Only candidates are kept for good.

On startup the pipeline fetches whatever the telescope still has available (its 10 most recent minutes at the
time of writing), so a flash shortly before a restart is not missed.

## Repository layout

```text
.
├── compose.yml              The two services, the shared data volume and the ~/candidates mount
├── download/
│   └── Dockerfile           Image for tart_download_data, from the tart_tools package
├── process/
│   ├── Dockerfile
│   ├── pyproject.toml       Python package; defines the transient_search and process_file commands
│   └── tart_transient/
│       ├── main.py          Energy calculation, detection, movie writing and the service loop
│       └── process.py       process_file: inspect a single file on the command line
└── example/                 Six minutes of sample data containing a bright flash
```

## Running the pipeline

### Requirements

- Docker with the Compose plugin. The two images need about 2.8 GB of disk (the download image is 0.95 GB
  and the process image 1.8 GB).
- A TART telescope that is publishing visibility data, reachable at `https://api.elec.ac.nz/tart/<target>`.

### Configuration

All settings come from a `.env` file in the repository root (or from the shell environment):

```sh
# .env
TARGET=mu-udm
THRESHOLD=0.2
```

| Variable | Used by | Meaning |
| --- | --- | --- |
| `TARGET` | both services | Telescope name. It selects the API to download from and is the top-level folder under `~/candidates`. |
| `THRESHOLD` | `process` | Deviation from a file's median energy, as a fraction, above which a snapshot is an outlier. `0.2` means 20 % above or below the median. |

**Both variables must be set.** `compose.yml` passes them through without a fallback, so an unset variable
reaches the containers as an empty string and overrides the defaults built into the images. With an empty
`THRESHOLD` the `process` service exits at startup with `ValueError: could not convert string to float: ''`.

Choosing `THRESHOLD`: in quiet data the snapshot energy stays within a few per cent of the median (about
-9 % to +5 % in recent `mu-udm` data), and the flash in the sample data raises it by 31-35 %, so the default
`0.2` sits well clear of both. Lower it to catch fainter events at the cost of more false candidates.

### Start

```sh
docker compose up --build -d
docker compose logs -f process
```

The `process` service logs one `Processing file` line per minute, followed by the median energy and either
`No outliers found` or the indices of the outlier snapshots. Candidates appear in
`~/candidates/<target>/<year>/<month>/<day>/` on the host.

The Python code is copied into the image, so changes under `process/` only take effect after a rebuild: run
`docker compose up --build -d` again.

To stop everything, run `docker compose down`. Add `-v` to delete the data volume as well; the candidates
in `~/candidates` are not affected.

## Output

For each candidate file `<name>.hdf` (live files are named `vis_<date>_<time>.hdf`), two files are written:

| File | Contents |
| --- | --- |
| `<name>.hdf` | A copy of the raw visibility data in HDF5. |
| `<name>.hdf.mp4` | A 256 x 256 grayscale movie with one frame per snapshot, at 1 frame per second. |

The month and day folders are not zero-padded (`2025/8/18`). The files are written by the container, so they
are owned by `root` on the host.

**Reading the movie.** Each frame is the sky image from one snapshot, scaled on its own: it is divided by its
own standard deviation, and 25 sigma maps to white. A flash therefore does not make a frame brighter overall.
It appears as a compact bright spot standing out more sharply from the background. The brightest pixel in an
ordinary frame is already above 25 sigma, so the peak is saturated in every frame: use the movie to see where
and when a flash occurred, not to compare how bright two flashes were.

## Sample data

`example/` contains six one-minute files recorded by the `mu-udm` telescope (Bel Air, Mauritius) on 2025-08-18,
from 08:41:42 to 08:47:50 UTC. A bright flash runs from 08:44:34 to 08:45:01 UTC and crosses the boundary
between two files:

| File | Starts (UTC) | Outlier snapshots at `THRESHOLD=0.2` |
| --- | --- | --- |
| `obs_00000.hdf` | 08:41:42 | none |
| `obs_00001.hdf` | 08:42:44 | none |
| `obs_00002.hdf` | 08:43:45 | 12, from 08:44:34 |
| `obs_00003.hdf` | 08:44:47 | 15, until 08:45:01 |
| `obs_00004.hdf` | 08:45:48 | none |
| `obs_00005.hdf` | 08:46:50 | none |

Because detection is per file, this single event produces two candidates.

Each file is an HDF5 file with a `vis` array of 60 snapshots by 276 baselines (`complex64`), the `timestamp` of
every snapshot, per-antenna `gains` and `phases`, the `antenna_positions` and `baselines`, and the telescope
`config`.

### Inspecting a single file

The `process_file` command runs the detection on one file without Docker. It prints the outlier indices, writes
a movie and plots the energy of every snapshot against time, with the median and threshold marked.

```sh
pip install -e ./process                     # or: cd process && poetry install
mkdir -p /tmp/candidates                     # the output directory must already exist
process_file --fpath example/obs_00002.hdf --out-path /tmp/candidates --threshold 0.2
```

- `--threshold` has no default and must be given.
- If the output directory does not exist, no movie is written, although a success message is still printed.
- The plot needs a display. On a headless machine it is not shown and nothing is saved.

### Running the pipeline on the sample

To watch the full pipeline produce a candidate, start the `process` service on its own and copy the sample
files into the data volume:

```sh
docker compose up -d --build --no-deps process
docker compose cp example/. process:/data_dir/
docker compose logs -f process
```

Within a few seconds the two candidate movies and the raw files appear in `~/candidates/mu-udm/2025/8/18/`.
The sample files date from 2025, so the service treats them as expired and deletes its copies from the volume
straight after processing; the files in `example/` are untouched.

This starts only the processing service, so nothing is downloaded. Run `docker compose down` when you are
done, or `docker compose up --build -d` to start the full pipeline.

The `transient_search` service is meant to run in the container. Outside Docker it needs a writable
`/candidates` directory and will crash on the first candidate otherwise.

### Downloading more data

`tart_get_archive_data` (also from `tart_tools`) fetches archived visibilities from the public TART archive:

```sh
pip install tart_tools
tart_get_archive_data --target mu-udm --start -60 --duration 10 --dir my_data
```

`--start` is an ISO-8601 timestamp, or a negative number of minutes before now, and `--duration` is in
minutes. Files are written as `obs_00000.hdf`, `obs_00001.hdf`, and so on.

The sample in `example/` can no longer be downloaded this way: when this was last checked (November 2026) the
archive held `mu-udm` data only from 2025-10-01 onwards.

## Known limitations

- **Reference level.** A snapshot is compared with the median of its own file. An event that crosses a file
  boundary produces two candidates, each with a partial movie. A source that is bright for a whole file has no
  quiet snapshots to compare against and is not detected.
- **Drops count too.** A fall in energy of more than `THRESHOLD` is flagged in the same way as a rise.
- **24 antennas.** The imaging step assumes a 24-antenna telescope. Data from an array with a different number
  of antennas will not be imaged correctly.
- **No error recovery.** If a file in the data volume cannot be read, the `process` service crashes on it. Docker
  restarts the service, which then hits the same file again, so nothing further is processed until the file is
  removed. If the container keeps restarting, check its log for an `OSError`.
- **Nothing prunes candidates.** They accumulate in `~/candidates` until you delete them.

## License

Released under the GNU General Public License, version 3. See [LICENSE](LICENSE).
