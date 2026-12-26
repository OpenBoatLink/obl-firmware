/* SPDX-License-Identifier: Apache-2.0 */
#include <oblfw/tick64.h>

#define HALF UINT32_C(0x80000000)

uint64_t oblfw_tick64_extend(uint64_t ref, uint32_t count)
{
	const uint32_t ahead = count - (uint32_t)ref;

	return ahead < HALF ? ref + ahead : ref - (UINT32_MAX - ahead) - 1u;
}
