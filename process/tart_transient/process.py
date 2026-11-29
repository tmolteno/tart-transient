import argparse
import os
import matplotlib.pyplot as plt
import numpy as np

from tart.imaging import visibility
from tart_transient.main import check_for_transients, create_movie_from_vis, energy_from_vis


def plot_energies(vis, threshold):
    energies = np.array([energy_from_vis(v.v) for v in vis["vis_list"]])
    t0 = vis["timestamps"][0]
    t1 = vis["timestamps"][-1]

    med_energy = np.median(energies)
    plt.figure(figsize=(10, 6))
    plt.plot(vis["timestamps"], energies, '.')
    plt.xlabel('Time')
    plt.ylabel('Energy')
    plt.hlines(med_energy, t0, t1, color='r', linestyle='--')
    plt.hlines(med_energy*(1+threshold), t0, t1, color='r', linestyle='--')
    plt.grid(True)
    plt.title('Snapshot Integrated Intensity vs Time')
    plt.show()


def process_file(fpath, out_path, threshold):
    vis = visibility.from_hdf5(fpath)

    f = os.path.basename(fpath)

    if check_for_transients(vis, threshold):
        create_movie_from_vis(vis, os.path.join(out_path, f"{f}.mp4"))
    plot_energies(vis, threshold)


def main():
    # Convert to argparse
    parser = argparse.ArgumentParser(description="Process a single HDF TART data file")
    parser.add_argument("--fpath", help="Path to the data file")
    parser.add_argument("--out-path", help="Path to the output directory")
    parser.add_argument("--threshold", type=float, help="Threshold for transients")
    args = parser.parse_args()

    # Use environment variables
    process_file(args.fpath, args.out_path, args.threshold)
