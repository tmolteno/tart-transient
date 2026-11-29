# TART Transient Search

There are two services. One which downloads vis data, and scans it. This happens in a working directory /data_dir inside a docker volume.

The second processes the downloaded data from /data_dir inside the docker container. The service moves interesting data to  docker volume mounted to ~/candidates.


## Sample Data

There is a sample data set in /example. It is a single bright flash from Mauritius.

    tart_get_archive_data --target mu-udm --start 2025-08-18T08:43:00Z --duration 6

This gets a single bright flash from Mauritius. This data is stored in /example
