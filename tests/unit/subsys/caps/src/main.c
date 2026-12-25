/* SPDX-License-Identifier: Apache-2.0 */
#include <string.h>
#include <zephyr/ztest.h>
#include <obl/base.h>
#include <oblfw/caps.h>

#define ALL(count) ((1u << (count)) - 1u)

ZTEST(caps, test_abilities)
{
	const uint32_t want = IS_ENABLED(CONFIG_OBLFW_TEST_CAPS_FULL)
				      ? ALL(OBLFW_CAP_COUNT)
				      : (OBLFW_CAP_RADIO | OBLFW_CAP_GNSS);

	zassert_equal(oblfw_caps_get()->abilities, want, "abilities 0x%x, want 0x%x",
		      oblfw_caps_get()->abilities, want);
}

ZTEST(caps, test_roles)
{
	const uint32_t want = IS_ENABLED(CONFIG_OBLFW_TEST_CAPS_FULL) ? ALL(OBLFW_ROLE_BIT_COUNT)
								      : OBLFW_ROLE_BIT_BOAT;

	zassert_equal(oblfw_caps_get()->roles, want);
}

ZTEST(caps, test_board_and_versions)
{
	const struct oblfw_caps *caps = oblfw_caps_get();

	zassert_str_equal(caps->board,
			  IS_ENABLED(CONFIG_OBLFW_TEST_CAPS_FULL) ? "full" : "minimal");
	zassert_equal(caps->core_version, obl_base_version());
	zassert_str_equal(caps->spec_version, "0.7.1");
	zassert_true(strlen(caps->fw_version) > 0u);
}

/* Each bit has its own name, and there is no name past the last bit. */
ZTEST(caps, test_names)
{
	for (uint32_t i = 0u; i < OBLFW_CAP_COUNT; i++) {
		zassert_not_null(oblfw_caps_ability_name(i));
		for (uint32_t k = 0u; k < i; k++) {
			zassert_true(strcmp(oblfw_caps_ability_name(i), oblfw_caps_ability_name(k)) != 0);
		}
	}
	zassert_is_null(oblfw_caps_ability_name(OBLFW_CAP_COUNT));
	for (uint32_t i = 0u; i < OBLFW_ROLE_BIT_COUNT; i++) {
		zassert_not_null(oblfw_caps_role_name(i));
	}
	zassert_is_null(oblfw_caps_role_name(OBLFW_ROLE_BIT_COUNT));
	zassert_str_equal(oblfw_caps_ability_name(0), "time-pulse");
	zassert_str_equal(oblfw_caps_ability_name(OBLFW_CAP_COUNT - 1u), "extra-ram");
	zassert_str_equal(oblfw_caps_role_name(0), "boat");
	zassert_str_equal(oblfw_caps_role_name(OBLFW_ROLE_BIT_COUNT - 1u), "safety");
}

ZTEST_SUITE(caps, NULL, NULL, NULL, NULL, NULL);
