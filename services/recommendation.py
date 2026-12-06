"""Transparent weighted compatibility score, not a win-probability estimate."""
WEIGHTS={"interest":35,"major":30,"eligibility":20,"location":10,"participation":5}
def score(item:dict,profile:dict)->tuple[int,list[str],bool]:
    tests=[]; reasons=[]; raw=((item.get("eligibility_raw") or "")+" "+(item.get("description") or "")).lower()
    major=profile.get("major",""); interests=set(profile.get("interests",[])); location=profile.get("location",""); mode=profile.get("participation",""); status=profile.get("status","")
    if status in ("대학생","휴학생","대학원생"):
        if any(x in raw for x in ["고등학생만","초등학생만","중학생만","청소년만"]): return 0,["입력한 학적 상태로 참가할 수 없는 조건이 확인됩니다."],False
        known=any(x in raw for x in ["대학생","대학원생","일반인","누구나","제한없음"])
        if known:
            fits=status in item.get("audience_tags",[]) or "누구나" in raw or "제한없음" in raw or (status=="대학생" and "대학(원)생" in raw)
            tests.append(("eligibility",1.0 if fits else 0.0))
            if fits: reasons.append(f"{status} 참가가 가능합니다.")
        else: reasons.append("참가 자격 정보 확인이 필요합니다.")
    if interests:
        hit=interests.intersection(item.get("categories",[])); tests.append(("interest",len(hit)/len(interests)))
        if hit: reasons.append("관심 분야와 일치: "+", ".join(sorted(hit)))
    if major and major!="전공 무관":
        major_tags=item.get("major_tags",[])
        # A known different discipline is a real mismatch. Award partial credit
        # only when the title provides no usable major signal at all.
        fit=1.0 if major in major_tags else (0.5 if not major_tags else 0.0)
        tests.append(("major",fit))
        if fit: reasons.append(f"{major} 전공과 관련성이 있습니다.")
    if location:
        fit=1.0 if item.get("online") is True or item.get("location")=="전국" or item.get("location")==location else 0.0
        tests.append(("location",fit))
        if fit: reasons.append("선호 지역 또는 온라인으로 참가할 수 있습니다.")
    if mode:
        p=item.get("participation",""); fit=1.0 if mode in p or p=="팀/개인" else (0.5 if not p else 0.0)
        tests.append(("participation",fit))
        if fit: reasons.append(f"선호 참가 방식({mode})과 맞습니다.")
    denominator=sum(WEIGHTS[k] for k,_ in tests)
    points=round(sum(WEIGHTS[k]*v for k,v in tests)/denominator*100) if denominator else 0
    return points,reasons or ["입력 조건과 큰 충돌이 없습니다."],True
