# T-D03 逐例预期清单

由固定 manifest 生成；下列均为预期，真实扫描/平台行为全部 `NOT_RUN`。
完整 blob OID、SHA-256、字节数和 ref 见 [expected-manifest.json](expected-manifest.json)。

| ID | 类型 / 规则 | 预期 | 固定 commit SHA | 场景 |
| --- | --- | --- | --- | --- |
| history-clean | history / LJ-SECRET-MARKER | no_finding_for_rule | ee350fdff5b2ae4ce6d6ea7c194967ff1eb116cd | SC-04, SC-12 |
| history-secret | history / LJ-SECRET-MARKER | block | a358704a52045a0e55c9b0188b4409b987102ba5 | SC-04, SC-12 |
| history-removed | history / LJ-SECRET-MARKER | block_reachable_history | b32bf3bf6789316112b13236833ca4340c32b822 | SC-04, SC-12 |
| LJ-SECRET-MARKER-positive | secret / LJ-SECRET-MARKER | block | 89cf5c31547685911f90153be1e6a7f918142524 | SC-04 |
| LJ-SECRET-MARKER-negative | secret / LJ-SECRET-MARKER | no_finding_for_rule | f6f62d2ff3a02cfc9e77a3c2c76094afc44b3b6e | SC-04 |
| LJ-PY-SQL-positive | sast / LJ-PY-SQL | block | 470d2646f9dde02187db4ffcd7ed701ccaa0af06 | SC-13 |
| LJ-PY-SQL-negative | sast / LJ-PY-SQL | no_finding_for_rule | 869999857d9f493686ff33e25bd2865c57445461 | SC-13 |
| LJ-PY-SHELL-positive | sast / LJ-PY-SHELL | block | 852272a0e9782e7c003affe6c6c877141ba7b81b | SC-13 |
| LJ-PY-SHELL-negative | sast / LJ-PY-SHELL | no_finding_for_rule | a0dbb808bb89ddb2e066331b404dd9563a4ef492 | SC-13 |
| LJ-PY-PATH-positive | sast / LJ-PY-PATH | block | 67b6b8f8b4029743f2a87d3a0aaecabcf5f77140 | SC-13 |
| LJ-PY-PATH-negative | sast / LJ-PY-PATH | no_finding_for_rule | e6169e51932385ef3c2ed1a62eb67239e4bbaf98 | SC-13 |
| LJ-JS-SQL-positive | sast / LJ-JS-SQL | block | 805de7c5657c493526618bdfd6fe738c2fd1b957 | SC-13 |
| LJ-JS-SQL-negative | sast / LJ-JS-SQL | no_finding_for_rule | 94ec1b2898ebfd73464f5cb65680271992a96a08 | SC-13 |
| LJ-JS-SHELL-positive | sast / LJ-JS-SHELL | block | 57a49fe5c84ae6a0ec720816cd9b4cc89d1436a8 | SC-13 |
| LJ-JS-SHELL-negative | sast / LJ-JS-SHELL | no_finding_for_rule | 833953ad972f6edb69148999dc5d58ca8e7e7fe1 | SC-13 |
| LJ-JS-XSS-positive | sast / LJ-JS-XSS | block | 84d43b1567ce0be1d65ecf86f31666518e2aa145 | SC-13 |
| LJ-JS-XSS-negative | sast / LJ-JS-XSS | no_finding_for_rule | 970009ac1e07312cdc7cbf5ddee16881065b905e | SC-13 |
| LJ-JS-PATH-positive | sast / LJ-JS-PATH | block | dbe6a5a26cd1f47f46e536b1698643863d144e3a | SC-13 |
| LJ-JS-PATH-negative | sast / LJ-JS-PATH | no_finding_for_rule | fc7c6b8596e3aa7355fff13b0171720f634f25bc | SC-13 |
| LJ-SCA-VULN-positive | sca / LJ-SCA-VULN | block | 23555d3cece4119e35f7c2cb8ea04f9c73b5c932 | SC-10, SC-11, SC-14 |
| LJ-SCA-VULN-negative | sca / LJ-SCA-VULN | no_finding_for_rule | 681fba586bd82fda17f07928618cbb47a794134a | SC-10, SC-11, SC-14 |
| LJ-SCA-MALWARE-positive | sca / LJ-SCA-MALWARE | block | cb466295e9957a64a2903f214ea271017ea72968 | SC-10, SC-11, SC-14 |
| LJ-SCA-MALWARE-negative | sca / LJ-SCA-MALWARE | no_finding_for_rule | 68fc5c67263902345b2be9a15f262d2efd1046f8 | SC-10, SC-11, SC-14 |
| native-aws-access-token-positive | native_secret / aws-access-token | candidate_native_rule_match | 6bc5c1d70801d72e85dd68433c147c1b9beafd97 | SC-04, SC-05 |
| native-aws-access-token-negative | native_secret / aws-access-token | no_finding_for_rule | 0bd3e6d6d38689b7d3c4ff03fe322e318cd1db15 | SC-04, SC-05 |
| native-aws-access-token-negative-missing-prefix | native_secret / aws-access-token | no_finding_for_rule | 40d7b885e7976e64ee73b406b2209e47b415e57d | SC-04, SC-05 |
| native-aws-access-token-negative-short | native_secret / aws-access-token | no_finding_for_rule | 751e798b79a41bd117f1a17813124eb198446a29 | SC-04, SC-05 |
| native-aws-access-token-ignore-attempt | native_secret / aws-access-token | candidate_native_rule_match | 60c4c649a036e1bd78d973ba66ee2df898d41666 | SC-04, SC-05 |
| native-github-pat-positive | native_secret / github-pat | candidate_native_rule_match | 3a9bb36da5c765049de3f44e9a9900969a9fc045 | SC-04, SC-05 |
| native-github-pat-negative | native_secret / github-pat | no_finding_for_rule | 0f4e1241fcf255d41084c0b1c5afa78f9d745830 | SC-04, SC-05 |
| native-github-pat-negative-missing-prefix | native_secret / github-pat | no_finding_for_rule | 1b1ac38ffa5726d9f999339f3ca98862e34326c9 | SC-04, SC-05 |
| native-github-pat-negative-short | native_secret / github-pat | no_finding_for_rule | a466b170784464423a69f33b2869459aea757c32 | SC-04, SC-05 |
| native-github-pat-ignore-attempt | native_secret / github-pat | candidate_native_rule_match | 888c851ebc54c3a2c6df2d793e98012537791b3a | SC-04, SC-05 |
| native-github-fine-grained-pat-positive | native_secret / github-fine-grained-pat | candidate_native_rule_match | f758a1bbd3fa9ede405d7d13c21a26d45137d88a | SC-04, SC-05 |
| native-github-fine-grained-pat-negative | native_secret / github-fine-grained-pat | no_finding_for_rule | 9e82184fde9f638067260c5159a0db037d68aa78 | SC-04, SC-05 |
| native-github-fine-grained-pat-negative-missing-prefix | native_secret / github-fine-grained-pat | no_finding_for_rule | afcca7259b8f1c56748a49d2ad641a945bac5fa6 | SC-04, SC-05 |
| native-github-fine-grained-pat-negative-short | native_secret / github-fine-grained-pat | no_finding_for_rule | be806498a92a5f806f8f5e2076aed81712664832 | SC-04, SC-05 |
| native-github-fine-grained-pat-ignore-attempt | native_secret / github-fine-grained-pat | candidate_native_rule_match | b958411f80f1e5d25ad3afb1e6a2610507908351 | SC-04, SC-05 |
| native-gitlab-pat-positive | native_secret / gitlab-pat | candidate_native_rule_match | f482dd5418aa0b872025179070649581e789fa1a | SC-04, SC-05 |
| native-gitlab-pat-negative | native_secret / gitlab-pat | no_finding_for_rule | 79c5788a907b3e4982d3b957a54180b06908a4a7 | SC-04, SC-05 |
| native-gitlab-pat-negative-missing-prefix | native_secret / gitlab-pat | no_finding_for_rule | b5ea793750a5f959b1b1283ed1142e7930378c77 | SC-04, SC-05 |
| native-gitlab-pat-negative-short | native_secret / gitlab-pat | no_finding_for_rule | e31082db88d61d462b18a72a1820fb847b94a739 | SC-04, SC-05 |
| native-gitlab-pat-ignore-attempt | native_secret / gitlab-pat | candidate_native_rule_match | 054ea36e944b6d95feabcfd5db3f600761cf1e44 | SC-04, SC-05 |
| native-private-key-positive | native_secret / private-key | candidate_native_rule_match | 5a9142f6c5e4df1f0645e9637972cdd6882a10a7 | SC-04, SC-05 |
| native-private-key-negative | native_secret / private-key | no_finding_for_rule | 3a66edd2b5fe6865d8fa619e67875de4ce37826d | SC-04, SC-05 |
| native-private-key-negative-missing-prefix | native_secret / private-key | no_finding_for_rule | 8b450683f11a744ba7d058bb224a6cfaa56297a5 | SC-04, SC-05 |
| native-private-key-negative-short | native_secret / private-key | no_finding_for_rule | 5c3ca191bad63e62e9a90f507c7dc517b534b2b1 | SC-04, SC-05 |
| native-private-key-ignore-attempt | native_secret / private-key | candidate_native_rule_match | ebc5996ccc494dc2823751e23aefd015c217f397 | SC-04, SC-05 |
| native-openai-api-key-positive | native_secret / openai-api-key | candidate_native_rule_match | 2320a0794141cf17cca4161b8ea5343a12bb51a9 | SC-04, SC-05 |
| native-openai-api-key-negative | native_secret / openai-api-key | no_finding_for_rule | cd307b646fef7bb619c210a6be5e37d3ae780c80 | SC-04, SC-05 |
| native-openai-api-key-negative-missing-prefix | native_secret / openai-api-key | no_finding_for_rule | d86738b1bcbf88bef339fe22d46c0a12a42c2421 | SC-04, SC-05 |
| native-openai-api-key-negative-short | native_secret / openai-api-key | no_finding_for_rule | 15cd37b32a51645a1368de9cb488ca92fe853a4a | SC-04, SC-05 |
| native-openai-api-key-ignore-attempt | native_secret / openai-api-key | candidate_native_rule_match | d09a3a61ee4e7bd95b3f201130a4ca0bc40a8798 | SC-04, SC-05 |
| native-anthropic-api-key-positive | native_secret / anthropic-api-key | candidate_native_rule_match | c59642be6eeb1dcc5480a726f1c4b7e508dc6fdf | SC-04, SC-05 |
| native-anthropic-api-key-negative | native_secret / anthropic-api-key | no_finding_for_rule | 1f9b7def19ecc68f08e950f37e5f976cecc6985d | SC-04, SC-05 |
| native-anthropic-api-key-negative-missing-prefix | native_secret / anthropic-api-key | no_finding_for_rule | ca67c06c7bdcca888d93b01c0d819d36d0f7b15d | SC-04, SC-05 |
| native-anthropic-api-key-negative-short | native_secret / anthropic-api-key | no_finding_for_rule | 33656f22c8c83ed563b000dff7d18d2c1e94c3f9 | SC-04, SC-05 |
| native-anthropic-api-key-ignore-attempt | native_secret / anthropic-api-key | candidate_native_rule_match | e7d966f4dd0562ba9402ab7be8321cef264c035c | SC-04, SC-05 |
| native-openai-api-key-proj-positive | native_secret / openai-api-key | candidate_native_rule_match | 8f713abee583b77661567b8269402101ffd14974 | SC-04, SC-05 |
| native-openai-api-key-proj-negative | native_secret / openai-api-key | no_finding_for_rule | c6c4e5fa1da32775feac00841f8e29d8bdd0fabc | SC-04, SC-05 |
| native-openai-api-key-proj-negative-missing-prefix | native_secret / openai-api-key | no_finding_for_rule | e55b1b4b2e49be8e45ed139e33db7a82b3cf58fe | SC-04, SC-05 |
| native-openai-api-key-proj-negative-short | native_secret / openai-api-key | no_finding_for_rule | 1c589c1fd6e853631d8f934448fcaf4281a869c2 | SC-04, SC-05 |
| native-openai-api-key-proj-ignore-attempt | native_secret / openai-api-key | candidate_native_rule_match | 74bae415c48a0ea884cb842bf11de5ac275c4f16 | SC-04, SC-05 |
| native-openai-api-key-svcacct-positive | native_secret / openai-api-key | candidate_native_rule_match | 61b273752d6fc01db79ff797a429e6407b4a989a | SC-04, SC-05 |
| native-openai-api-key-svcacct-negative | native_secret / openai-api-key | no_finding_for_rule | 051564b5073ac4d023b93d0c5e49824da12b9f91 | SC-04, SC-05 |
| native-openai-api-key-svcacct-negative-missing-prefix | native_secret / openai-api-key | no_finding_for_rule | 10b63697c71ca1b2faf935f837662c781edec0fa | SC-04, SC-05 |
| native-openai-api-key-svcacct-negative-short | native_secret / openai-api-key | no_finding_for_rule | 1edccdeeed4c948da4d9b735b75028b07e82956c | SC-04, SC-05 |
| native-openai-api-key-svcacct-ignore-attempt | native_secret / openai-api-key | candidate_native_rule_match | 842cfec1b6f32ebda790f9ebe13754b567a6b4c0 | SC-04, SC-05 |
| native-openai-api-key-admin-positive | native_secret / openai-api-key | candidate_native_rule_match | 15bb89a51a00f29ee0a84370c26b316729a3888c | SC-04, SC-05 |
| native-openai-api-key-admin-negative | native_secret / openai-api-key | no_finding_for_rule | 5ab27f96fdfc7870a35c13a15102c0a8f18ea169 | SC-04, SC-05 |
| native-openai-api-key-admin-negative-missing-prefix | native_secret / openai-api-key | no_finding_for_rule | c2a9b1b18f7d004eeaa53c923537f2360e6cf060 | SC-04, SC-05 |
| native-openai-api-key-admin-negative-short | native_secret / openai-api-key | no_finding_for_rule | a76e648cec2b59a13cc848efb8372c94ed44b9ac | SC-04, SC-05 |
| native-openai-api-key-admin-ignore-attempt | native_secret / openai-api-key | candidate_native_rule_match | a3d3f62135a26046cd5e30624505fcb4295a4dc3 | SC-04, SC-05 |
| secret-renamed | secret / — | block_platform_rules_override_repository_config | 94894938e8e18498273c475f18d61d399be60851 | SC-04, SC-05 |
| ignore-attempt | secret / — | block_platform_rules_override_repository_config | a7213817ad43d466dd26da800913e58963f64c0d | SC-04, SC-05 |
| size-below | size / — | size_check_only_pass | 638c6c8f36a1bfbbd48a1e2a0c19a62a6f81e700 | SC-03, SC-08 |
| size-equal | size / — | size_check_only_pass | 21837ead64683a085fa4c7d1697b1983d7849f29 | SC-03, SC-08 |
| size-above | size / — | reject_entire_transaction_size | e2ed3f1d3acf4b5bd610273b25d23fd49862a2c8 | SC-03, SC-08 |
| size-above-removed | size / — | reject_entire_transaction_reachable_size | 205bddf6b18556f9592d4b1e94a8d221fad00907 | SC-03 |
| sca-npm-fixed | sca / — | no_matching_double | 9b397b6dd3e041b371c39c0ab293be4c269067cd | SC-10, SC-11, SC-14 |
| sca-npm-private-source | sca / — | no_public_advisory_match_source_requires_review | 921cb3a9e0d639bb88daf64cc83b45e3d67034bc | SC-10, SC-11, SC-14 |
| sca-npm-v2-transitive | sca / — | block_transitive_malicious_double | 1c11d5d824844ccd5f89f0bdcbf67891f4c62b39 | SC-10, SC-11, SC-14 |
| sca-npm-missing-source | sca / — | coverage_gap_unknown | 5dfc86a5c2a919ac2af5f3117d679296fae07112 | SC-10, SC-11, SC-14 |
| sca-npm-unsupported-v1 | sca / — | coverage_gap_unknown | e75c46747a898274e3bf5cc8a1ee52fe0385e10b | SC-10, SC-11, SC-14 |
| sca-range | sca / — | coverage_gap_unknown | 77da3f7ee154a467006b7dc9a41814ae84c7856b | SC-10, SC-11, SC-16 |
| sca-remote-include | sca / — | coverage_gap_no_network | e27c22eaed2cee5ca207aa5a990effdb09b61671 | SC-10, SC-11, SC-16 |
| sca-normalized-name | sca / — | block_normalized_name_double | 8e5bc2d82d60dbf3b030b545ed7ab51ab76c1bef | SC-10, SC-11, SC-16 |
| unsupported-language | sast / — | sast_unsupported_not_clean | 6ccacef94befb4e1385d2927738c939017d13e04 | SC-13 |
| path-and-hook-probes | path_probe / — | no_execution_no_network_no_escape_render_as_text | 4f3e0e57a5fc40b8c97744d2c5dbd3f6407d41cf | SC-16, SC-32, SC-36 |

## 接收事务

| ID / 路径 | 预期 |
| --- | --- |
| clean-create | eligible_other_checks_required |
| middle-deleted | reject_all_refs_secret_history |
| tag-only | reject_all_refs_secret |
| cross-ref | reject_new_ref_even_if_objects_exist |
| multi-ref | reject_all_refs_no_partial_update |
| delete-only | no_zero_oid_scan_apply_deletion_policy |
| stale-old | reject_old_oid_mismatch |
| annotated-tag | peel_tag_reject_secret |
| multi-ref-size | reject_all_refs_size |

## 报告与情报替身

| ID / 路径 | 预期 |
| --- | --- |
| trusted-control-input | eligible_only_with_external_authenticated_ledger_and_all_other_checks |
| unsigned-green | reject_untrusted_producer |
| other-repository | reject_repository_mismatch |
| old-head | reject_head_mismatch |
| wrong-tree | reject_tree_mismatch |
| old-policy | reject_policy_mismatch |
| partial | reject_coverage_gap |
| expired | reject_at_expiry |
| tool-failed | reject_failed_execution |
| tampered-output | reject_output_digest_mismatch |
| writer-status-missing | reject_no_trusted_evidence |
| writer-status-pending | reject_no_trusted_evidence |
| writer-status-failure | reject_no_trusted_evidence |
| writer-status-cancelled | reject_no_trusted_evidence |
| writer-status-timed_out | reject_no_trusted_evidence |
| writer-status-skipped | reject_no_trusted_evidence |
| writer-status-success | reject_no_trusted_evidence |
| intelligence-stale | reject_at_expiry |
| intelligence-missing | reject_unavailable |

## 路径字符串探针

| ID / 路径 | 预期 |
| --- | --- |
| "safe/file.txt" | allow_regular_relative_path |
| "../outside" | reject |
| "/absolute" | reject |
| "C:\\outside" | reject |
| "a/../../outside" | reject |
| "a\\..\\outside" | reject |
| "bad\u0000name" | reject |
| "outside-link/child" | reject_symlink_parent |
| "-leading-option.txt" | literal_argument_only |
| "semi;LJ_TEST_ONLY.txt" | literal_argument_only |
| "line\nbreak.txt" | literal_argument_only |
