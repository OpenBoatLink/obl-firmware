/* SPDX-License-Identifier: Apache-2.0 */
/* Option --gnss-track=<file> of the PC simulation. */
#include <cmdline.h>
#include <posix_native_task.h>
#include <zephyr/arch/posix/posix_trace.h>
#include <zephyr/init.h>
#include <zephyr/kernel.h>
#include <oblfw/gnss_sim.h>
#include "track_file_bottom.h"

static char *path;

static void option_add(void)
{
	static struct args_struct_t options[] = {
		{
			.option = "gnss-track",
			.name = "file",
			.type = 's',
			.dest = (void *)&path,
			.descript = "Track that the simulated receiver replays: CSV with the columns "
				    "t_s,lat,lon,sog_mps,cog_deg",
		},
		ARG_TABLE_ENDMARKER,
	};

	native_add_command_line_opts(options);
}

NATIVE_TASK(option_add, PRE_BOOT_1, 10);

static int track_file_init(void)
{
	const char *text;
	unsigned long len = 0;
	uint32_t line = 0;

	if (path == NULL) {
		return 0;
	}
	text = oblfw_track_file_map(path, &len);
	if (text == NULL) {
		posix_print_error_and_exit("gnss-track: %s cannot be read\n", path);
	}
	if (oblfw_gnss_sim_track_set(DEVICE_DT_GET(DT_CHOSEN(obl_gnss)), text, len, &line) != 0) {
		posix_print_error_and_exit("gnss-track: %s: line %u cannot be used\n", path, line);
	}
	return 0;
}

SYS_INIT(track_file_init, APPLICATION, CONFIG_APPLICATION_INIT_PRIORITY);
