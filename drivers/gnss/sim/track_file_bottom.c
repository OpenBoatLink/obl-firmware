/* SPDX-License-Identifier: Apache-2.0 */
/* Host side: reads the track file with the calls of the host. */
#include <fcntl.h>
#include <stddef.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include "track_file_bottom.h"

const char *oblfw_track_file_map(const char *path, unsigned long *len)
{
	const int fd = open(path, O_RDONLY);
	struct stat st;
	void *text = MAP_FAILED;

	if (fd < 0) {
		return NULL;
	}
	if (fstat(fd, &st) == 0 && S_ISREG(st.st_mode) && st.st_size > 0) {
		text = mmap(NULL, (size_t)st.st_size, PROT_READ, MAP_PRIVATE, fd, 0);
		*len = (unsigned long)st.st_size;
	}
	(void)close(fd);
	return text != MAP_FAILED ? text : NULL;
}
