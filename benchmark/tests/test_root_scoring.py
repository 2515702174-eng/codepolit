"""Root labels are independent of the detector's IDs and evidence upgrades."""
from benchmark.root_scoring import score, aggregate


def hit(selector='#expected', level='confirmed'):
    return {'id':'predicted', 'rootCauseId':'label-root', 'ruleId':'text-clipping',
            'selector':selector, 'reliability':level, 'viewport':{'id':'mobile-390'}}


LABEL = {'id':'label-root', 'symptoms':[{'ruleIds':['text-clipping'],
                                      'target':{'kind':'selector','selector':'#expected'}}]}


def test_equal_predicted_id_cannot_replace_matching_target():
    result = score([LABEL], [hit('#wrong')], 'mobile-390')
    assert (result['tp'], result['fp'], result['fn']) == (0, 1, 1)


def test_suspected_is_not_a_strict_root_true_positive():
    result = score([LABEL], [hit(level='suspected')], 'mobile-390')
    assert (result['tp'], result['fn'], result['suspected']) == (0, 1, 1)


def test_one_group_cannot_satisfy_two_independent_roots():
    result = score([LABEL, {**LABEL, 'id':'another-root'}], [hit()], 'mobile-390')
    assert (result['tp'], result['fn']) == (1, 1)


def test_duplicate_groups_do_not_inflate_root_recall():
    result = score([LABEL], [hit(), hit()], 'mobile-390')
    assert (result['tp'], result['fn'], result['duplicates']) == (1, 0, 1)


def test_unrelated_confirmed_child_cannot_confirm_matching_suspected_child():
    grouped = {**hit(), 'evidenceStatus':'confirmed', 'relatedRuleHits':[hit('#wrong'), hit(level='suspected')]}
    result = score([LABEL], [grouped], 'mobile-390')
    assert result['tp'] == 0 and result['fn'] == 1


def test_missing_root_labels_remain_unavailable():
    result = aggregate([{'fixtureValid':True, 'scanFailed':False}])
    assert result['unavailableRecords'] == 1
    assert result['precision'] is None and not result['completeLabelCoverage']
