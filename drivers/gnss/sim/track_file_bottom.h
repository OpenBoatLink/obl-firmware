/* SPDX-License-Identifier: Apache-2.0 */
/* Host side of the track file option. */
#ifndef OBLFW_GNSS_SIM_TRACK_FILE_BOTTOM_H_
#define OBLFW_GNSS_SIM_TRACK_FILE_BOTTOM_H_

/* The text of the file, kept until the program ends; NULL when it cannot be read or is empty. */
const char *oblfw_track_file_map(const char *path, unsigned long *len);

#endif /* OBLFW_GNSS_SIM_TRACK_FILE_BOTTOM_H_ */
