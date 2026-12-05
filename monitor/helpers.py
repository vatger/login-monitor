def split_compare(cs1: str, cs2: str) -> bool:
    """
    Compares two callsigns only by prefix and suffix while replacing DEP->APP, such that EDDF_1_DEP ~ EDDF_N_APP.
    This allows to match connection to endorsement
    :param cs1: Callsign 1
    :param cs2: Callsign 2
    :return:
    """
    return cs1.split('_')[0] == cs2.split('_')[0] and cs1.split('_')[-1].replace('DEP', 'APP') == cs2.split('_')[-1].replace('DEP', 'APP')


def string_multiple(fam: str) -> str:
    out = ""
    if '+' in fam:
        sub_reqs = [r.strip() for r in fam.split("+")]
        for i in range(len(sub_reqs) - 1):
            out += sub_reqs[i] + " AND "
        out += sub_reqs[-1]
    else:
        return fam
    return out


def stringify_fams(required_fams):
    return " AND ".join(string_multiple(fam) for fam in required_fams)


def check_user_familiarisations(user_fams, required_fams):
    """
    All listed familiarisations and all components joined by '+' are required.
    """
    user_fams_set = {fam.upper() for fam in user_fams}
    required = (part.strip().upper() for req in required_fams for part in req.split("+"))
    return all(fam in user_fams_set for fam in required if fam)
