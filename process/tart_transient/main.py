import os
import time
import shutil
import cv2
import datetime
from tart.imaging import visibility
from tart.imaging import imaging
from tart.imaging import calibration
from tart.util import utc

import numpy as np
from scipy import stats


def energy_from_vis(v):
    abs_v2 = np.abs(v*np.conj(v))
    return np.sum(abs_v2)


def create_movie_from_vis(vis, output_filename):
    imsize = 256
    gains = vis["gain"]
    phase_offset = vis["phase_offset"]

    # Create a movie from the list of images which are numpy arrays (cal_ift).
    #
    movie = []
    for v, ts in zip(vis["vis_list"], vis["timestamps"]):
        assert v.timestamp == ts
        cal_vis = calibration.CalibratedVisibility(v)

        cal_vis.set_gain(np.arange(24), gains)
        cal_vis.set_phase_offset(np.arange(24), phase_offset)

        cal_ift, cal_extent, n_fft, bin_width = \
            imaging.image_from_calibrated_vis(cal_vis, nw=imsize / 4, num_bin=imsize)

        # Now add cal_ift to a movie
        cal_ift = np.abs(cal_ift)**2
        movie.append(cal_ift)

    fourcc = cv2.VideoWriter_fourcc(*'mp4v') # Codec for MP4
    fps = 1
    frame_size = (imsize, imsize)

    # Initialize VideoWriter
    out = cv2.VideoWriter(output_filename, fourcc, fps, frame_size)

    # Write frames
    for frame in movie:
        cal_scaled = frame / np.std(frame)
        print(f"Frame max {np.max(cal_scaled)}")
        cal_scaled = np.clip((255/25)*cal_scaled, 0, 255)
        scaled_image = np.array(cal_scaled, dtype=np.uint8)

        # If your frames are RGB, convert to BGR for OpenCV
        out.write(cv2.cvtColor(scaled_image, cv2.COLOR_RGB2BGR))

    # Release the VideoWriter
    out.release()

    print(f"Movie '{output_filename}' created successfully.")


def output_path(target,timestamp):
    # Generate a unique filename based on the timestamp consisting of year/month/day
    year = timestamp.year
    month = timestamp.month
    day = timestamp.day
    out_path = os.path.join('/candidates', target,f"{year}", f"{month}", f"{day}")
    # Create this directory if it doesn't exist
    os.makedirs(out_path, exist_ok=True)
    return out_path


def check_for_transients(vis, threshold):
    energies = np.array([energy_from_vis(v.v) for v in vis["vis_list"]])
    mean_energy = np.median(energies)
    mad_energy = stats.median_abs_deviation(energies)
    print(f"    Median Energy: {mean_energy}")
    print(f"       MAD Energy: {mad_energy}")

    outliers = np.where(
        (energies > mean_energy * (1+threshold)) |
        (energies < mean_energy * (1-threshold))
    )

    if len(outliers[0]) > 0:
        print(f"    Outliers found at indices: {outliers[0]}")
        return True
    else:
        print("    No outliers found")
        return False

    return False


def process_data(target, dir, threshold):
    # Process data from target file
    print(f"Processing data from {target}")

    expired_time = datetime.timedelta(minutes=15)

    # Define a processed list typehint list
    processed_list: list[str] = []
    ts_list: list[datetime.datetime] = []

    while (True):
        # List files from the directory /data_dir ending in .hdf
        #
        files = [f for f in os.listdir(dir) if f.endswith(".hdf")]

        for f in files:
            fpath = os.path.join(dir, f)

            if fpath in processed_list:
                continue

            print(f"Processing file: {f}")
            time.sleep(0.1)
            vis = visibility.from_hdf5(fpath)

            ts = vis["timestamps"][0]
            if check_for_transients(vis, threshold):
                out_path = output_path(target, ts)
                create_movie_from_vis(vis, os.path.join(out_path, f"{f}.mp4"))
                shutil.copy(fpath, os.path.join(out_path, f))

            processed_list.append(fpath)
            ts_list.append(ts)

        # Now delete the files are older than expired_time old
        for ts, fpath in zip(ts_list, processed_list):
            timedifference = utc.now() - ts
            if timedifference > expired_time:
                print(f"Deleting file: {fpath}")
                os.remove(fpath)

                # Remove the element from the delete_list
                processed_list.remove(fpath)
                ts_list.remove(ts)

         # Sleep for 1 second
        time.sleep(1)


def main():
    target = os.environ.get("TARGET", "/target")
    data_dir = os.environ.get("DATA_DIR", "/data_dir")
    threshold = float(os.environ.get("THRESHOLD", 0.2))

    # Use environment variables
    process_data(target, data_dir, threshold)
