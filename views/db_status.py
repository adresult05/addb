from datetime import date

import streamlit as st

from utils import auth as A
from utils import config as C
from utils import data as D
from utils import ui as UI

TABLE_COLS = ["순번", "입력날짜", "담당부서", "진행상황", "병원명", "병원소재지", "분과",
              "연락처", "담당자", "문의이유", "유입경로", "비고"]
KIND_ICON = {"영업": "📝", "이관": "🔀", "배정": "📥", "배정취소": "↩️", "등록": "🆕",
             "무효": "🚫", "중복": "👯", "수정": "🏥"}


def _status_style(val):
    bg = C.STATUS_COLORS.get(str(val).strip())
    return f"background-color: {bg}; color: #1F2A37;" if bg else ""


def _status_badge(val) -> str:
    bg = C.STATUS_COLORS.get(str(val).strip(), "#EDEDED")
    return (f"<span style='background:{bg};padding:3px 10px;border-radius:10px;"
            f"font-size:.85rem;font-weight:700;color:#1F2A37'>{val}</span>")


def _field(col, label, value):
    col.markdown(f"<div class='fieldlabel'>{label}</div>"
                 f"<div class='fieldvalue'>{value or '-'}</div>", unsafe_allow_html=True)


def _note_field(no: str, current: str):
    """비고: 평소엔 값만 보이고, 연필 버튼을 누르면 기존 값이 담긴 입력칸으로 바뀝니다."""
    edit_key = f"note_edit_{no}"
    editing = st.session_state.get(edit_key, False)

    st.markdown("<div class='fieldlabel'>비고 (캠페인·특이사항)</div>", unsafe_allow_html=True)
    if not editing:
        c1, c2 = st.columns([6, 1], vertical_alignment="center")
        c1.markdown(f"<div class='fieldvalue'>{current or '-'}</div>", unsafe_allow_html=True)
        if c2.button("✏️ 수정", key=f"note_edit_btn_{no}", width="stretch"):
            st.session_state[edit_key] = True
            st.session_state[f"note_{no}"] = current   # 기존 값을 채운 채로 열기
            st.rerun()
        return

    c1, c2, c3 = st.columns([5, 1, 1], vertical_alignment="bottom")
    val = c1.text_input("비고", key=f"note_{no}", label_visibility="collapsed",
                        placeholder="예: 브마팀 메타_AI마케팅")
    if c2.button("저장", key=f"note_save_{no}", type="primary", width="stretch"):
        D.update_note(no, val.strip())
        st.session_state[edit_key] = False
        st.toast(f"{no} 비고를 {'저장했습니다' if val.strip() else '지웠습니다'}.", icon="✅")
        st.rerun()
    if c3.button("취소", key=f"note_cancel_{no}", width="stretch"):
        st.session_state[edit_key] = False
        st.rerun()


def _pick(col, label, options, current, **kw):
    """드롭다운. 비울 수 있고, 예전 값이 목록에 없어도 사라지지 않게 끝에 붙여 보여줍니다."""
    opts = [""] + list(options)
    if current and current not in opts:
        opts.append(current)
    return col.selectbox(label, opts, index=opts.index(current or ""),
                         format_func=lambda v: v or "(없음)", **kw)


def _edit_db_form(no: str, rec):
    """DB 내용 수정 — 통화하다 알게 된 내용(유입경로가 사실은 소개였다 등)을 고칩니다.
    순번·입력날짜는 바뀌면 안 되고, 담당부서·진행상황은 배정/영업로그로만 바뀌어야 해서 뺐습니다."""
    # container(key=…) 는 CSS 로 이 버튼만 작게 만들기 위한 것입니다 (utils/ui.py 참고)
    with st.container(key=f"dbedit_{no}"), st.popover("🏥 DB 내용 수정"):
        st.caption("통화하면서 알게 된 내용을 고칩니다. "
                   "순번 · 입력날짜 · 담당부서 · 진행상황은 여기서 바꿀 수 없습니다.")
        with st.form(f"edit_db_{no}"):
            c1, c2 = st.columns(2)
            name = c1.text_input("병원명", value=rec["병원명"], key=f"ed_name_{no}")
            addr = c2.text_input("병원소재지", value=rec["병원소재지"], key=f"ed_addr_{no}",
                                 help="'서울시 강남구', '부산광역시' 처럼 저장됩니다. "
                                      "동·번지를 적어도 시·구까지만 남습니다.")
            c3, c4 = st.columns(2)
            dept = _pick(c3, "분과", C.DEPARTMENTS, rec["분과"], key=f"ed_dept_{no}")
            channel = _pick(c4, "유입경로", C.CHANNELS, rec["유입경로"], key=f"ed_ch_{no}")
            c5, c6 = st.columns(2)
            phone = c5.text_input("연락처", value=rec["연락처"], key=f"ed_phone_{no}",
                                  help="010-1234-5678 형태로 저장됩니다.")
            owner = c6.text_input("담당자", value=rec["담당자"], key=f"ed_owner_{no}")
            etc = st.text_input(f"유입경로가 '{C.CHANNEL_ETC}'일 때 실제 경로",
                                value=rec["유입경로_기타"], key=f"ed_chetc_{no}",
                                placeholder="예: 당근마켓 / 전시회에서 명함",
                                help=f"유입경로를 '{C.CHANNEL_ETC}' 로 둘 때만 저장됩니다.")

            if st.form_submit_button("저장", type="primary"):
                try:
                    changes = D.update_db_fields(no, {
                        "병원명": name, "병원소재지": addr, "분과": dept,
                        "연락처": phone, "담당자": owner, "유입경로": channel,
                        "유입경로_기타": etc if channel == C.CHANNEL_ETC else "",
                    }, A.current_user()["id"])
                except Exception as e:
                    st.error(f"저장하지 못했습니다: {e}")
                    return
                if changes:
                    st.toast(f"{no} 내용을 수정했습니다 ({len(changes)}개 항목).", icon="✅")
                    st.rerun()
                st.toast("바뀐 내용이 없습니다.", icon="ℹ️")


def _long_text(label, value):
    """긴 문의내용용: 줄바꿈 유지 + 전체 폭 사용"""
    st.markdown(f"<div class='fieldlabel'>{label}</div>", unsafe_allow_html=True)
    st.markdown((value or "-").replace("\n", "  \n"))


def render():
    user = A.current_user()
    st.title("DB 현황 / 영업로그")

    options = (["전체", C.UNASSIGNED] if user["role"] == "admin" else []) + A.visible_teams()
    # 처음 들어오면 내 팀이 골라져 있게. (팀이 없는 계정이면 맨 앞 = '전체')
    # 한 번 바꾸면 그 선택이 유지됩니다 — setdefault 라 덮어쓰지 않습니다.
    st.session_state.setdefault("team_sel", user["team"] if user["team"] in options else options[0])
    team = st.radio("팀", options, horizontal=True, key="team_sel")

    db = D.load_db()
    if team == C.UNASSIGNED:
        db = db[db["담당부서"] == ""]
    elif team != "전체":
        db = db[db["담당부서"] == team]

    f1, f2, f3 = st.columns([2, 1, 1])
    statuses = f1.multiselect("진행상황", C.STATUSES, placeholder="전체")
    month = f2.selectbox("입력월", ["전체"] + sorted(db["입력월"].unique(), reverse=True))
    kw = f3.text_input("병원명 · 연락처 검색")

    view = db
    if statuses:
        view = view[view["진행상황"].isin(statuses)]
    if month != "전체":
        view = view[view["입력월"] == month]
    if kw:
        view = view[view["병원명"].str.contains(kw, case=False) | view["연락처"].str.contains(kw)]
    view = D.sort_by_no(view).reset_index(drop=True)

    c1, c2 = st.columns([3, 1], vertical_alignment="center")
    c1.caption(f"{len(view):,}건 · 행을 클릭하면 상세/영업로그가 열립니다")
    with c2:                      # 지금 필터된 목록 그대로 내려받기
        UI.download_csv(view.drop(columns=["입력월"], errors="ignore"),
                        f"DB목록_{team}_{date.today():%Y%m%d}.csv",
                        key=f"dl_{team}", width="stretch",
                        help="현재 팀·진행상황·검색 조건이 적용된 목록을 엑셀용 CSV로 받습니다.")

    shown = view[TABLE_COLS].copy()
    shown["담당부서"] = shown["담당부서"].replace("", C.UNASSIGNED)
    styled = shown.style.map(_status_style, subset=["진행상황"])   # 진행상황 색 구분
    event = st.dataframe(styled, hide_index=True, width="stretch", height=340,
                         on_select="rerun", selection_mode="single-row", key=f"tbl_{team}")
    rows = event.selection.rows
    if not rows:
        st.info("👆 표에서 DB를 선택해주세요.")
        return
    _detail(view.iloc[rows[0]]["순번"], user)


def _detail(no: str, user: dict):
    db = D.load_db()
    rec = db[db["순번"] == no].iloc[0]

    st.divider()
    st.subheader(f"{no} · {rec['병원명']}")
    dups = D.find_similar(rec["연락처"], rec["병원명"], exclude_no=no)
    if not dups.empty:
        with st.expander(f"⚠️ 연락처·병원명이 같은 DB가 {len(dups)}건 더 있습니다", expanded=False):
            st.dataframe(dups[["순번", "입력날짜", "담당부서", "진행상황", "병원명", "연락처"]],
                         hide_index=True, width="stretch")
    left, right = st.columns([3, 2], gap="large")

    # ── 좌: DB 상세 ──
    with left:
        sc = st.columns([1.3, 1.5, 4], vertical_alignment="center")
        sc[0].markdown(f"<span class='fieldlabel' style='display:inline'>진행상황</span> &nbsp;"
                       f"{_status_badge(rec['진행상황'])}", unsafe_allow_html=True)
        with sc[1]:
            _edit_db_form(no, rec)
        r1 = st.columns(3)
        _field(r1[0], "순번", rec["순번"])
        _field(r1[1], "입력날짜", rec["입력날짜"])
        _field(r1[2], "담당부서", rec["담당부서"] or C.UNASSIGNED)
        r2 = st.columns(3)
        _field(r2[0], "병원명", rec["병원명"])
        _field(r2[1], "병원소재지", rec["병원소재지"])
        _field(r2[2], "분과", rec["분과"])
        r3 = st.columns(3)
        _field(r3[0], "연락처", rec["연락처"])
        _field(r3[1], "담당자", rec["담당자"])
        channel = rec["유입경로"]
        if rec["유입경로_기타"]:
            channel = f"{channel} ({rec['유입경로_기타']})"
        _field(r3[2], "유입경로", channel)
        _note_field(no, rec["비고"])
        r4 = st.columns([2, 1])
        _field(r4[0], "문의이유", rec["문의이유"])
        _field(r4[1], "상담 가능 날짜", rec["상담가능날짜"])
        _long_text("세부문의사항", rec["세부문의사항"])

        st.markdown("&nbsp;")
        label = "이관" if rec["담당부서"] else "배정"
        with st.expander(f"🔀 DB {label}"):
            others = [t for t in C.TEAMS if t != rec["담당부서"]]
            # 이미 배정된 DB는 미할당으로 되돌릴 수 있고, 미할당 DB는 바로 무효 처리할 수 있음
            others = others + ([C.UNASSIGNED] if rec["담당부서"] else [C.MARK_INVALID])
            to_team = st.selectbox(f"{label}할 팀 / 처리", others, key=f"to_{no}")
            btn = {C.MARK_INVALID: "무효 처리하기",
                   C.UNASSIGNED: "미할당으로 되돌리기"}.get(to_team, f"{label}하기")
            if st.button(btn, key=f"transfer_{no}"):
                if to_team == C.MARK_INVALID:
                    D.mark_invalid_many([no], user["id"])
                    st.toast(f"{no} 무효 처리했습니다.", icon="✅")
                elif to_team == C.UNASSIGNED:
                    D.unassign_db(no, user["id"])
                    st.toast(f"{no} 배정을 취소했습니다. 메인 화면의 미할당 DB에서 다시 배정할 수 있습니다.",
                             icon="↩️")
                else:
                    D.transfer_db(no, to_team, user["id"])
                    st.toast(f"{no} → {to_team} {label} 완료", icon="✅")
                st.rerun()

    # ── 우: 영업로그 ──
    with right:
        st.markdown("#### 영업로그 작성")
        with st.form(f"log_form_{no}", clear_on_submit=True):
            c1, c2 = st.columns(2)
            log_date = c1.date_input("날짜", value=date.today())
            cur = C.STATUSES.index(rec["진행상황"]) if rec["진행상황"] in C.STATUSES else 0
            status = c2.selectbox("진행상황", C.STATUSES, index=cur)
            content = st.text_area("내용 (선택)", height=100,
                                   placeholder="무슨 얘기를 했는지 적어두면 나중에 맥락을 알 수 있습니다. "
                                               "비워두면 진행상황만 기록됩니다.")
            if st.form_submit_button("로그 저장", type="primary"):
                # 내용을 비우면 진행상황 이름을 대신 넣습니다. (히스토리에 빈 칸이 남지 않게)
                D.add_log(no, log_date, status, content.strip() or status, user["id"])
                st.toast(f"{no} · {status} 영업로그가 저장되었습니다.", icon="✅")
                st.rerun()

        st.markdown("#### 진행 히스토리")
        logs = D.load_logs()
        logs = logs[logs["순번"] == no].sort_values(["날짜", "기록시각"], ascending=False)
        if logs.empty:
            st.caption("기록이 없습니다.")
        for _, lg in logs.iterrows():
            with st.container(border=True):
                st.markdown(f"**{lg['날짜']}** · {KIND_ICON.get(lg['유형'], '')} {lg['진행상황']}"
                            f"  \n<small>{lg['작성자']}</small>", unsafe_allow_html=True)
                st.write(lg["내용"])
