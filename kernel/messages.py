"""Explicitly selected, non-critical console strings for service bank 15."""

# Only resident printstr calls may use these. Boot, faults and timed IR
# output stay resident. The byte index is private to a single ROM build.
MESSAGES=tuple("""
helptext memtext vertext abitext help2text mounttext help3text help4text
empty saved removed renamed zero_msg missing badnametext fulltext notdirtext
isdirtext existtext busytext notemptytext readonlytext stattext nested
scriptlongtext romruntext patchusage staged discarded statusactive statusbase
statusstaged statusclean patchnone_text patchinvalid_msg patchfull_msg
patchnone_msg patchcorrupt_msg df_head df_tail activated restored histhead
histfactory histvalidtxt histemptytxt histinvalidtxt histrolled histnorevtxt
normalbanner histstage histhistory histgctxt resetdone resetwarning
largeunsupported_text unknown app_invalid_msg app_disabled_msg app_path_msg
app_help_msg pages_legend coverlimit bg_started bg_bad bg_heading bg_stop_first
bg_none_msg bg_killed bg_stopped
init_bad_msg init_missing_msg init_return_msg
""".split())

def build_messages(g):
    globals().update(g)
    assert len(set(MESSAGES))==len(MESSAGES)<=128 and set(MESSAGES)==set(banked_text)
    label('service_message')
    cp(len(MESSAGES)); emit(0xd0)  # RET NC before doubling an invalid index
    emit(0x87,0x5f,0x16,0)
    hl('message_table'); emit(0x19,0x2a,0x66,0x6f)
    jp('puts')  # fixed console path returns through the original thunk
    label('message_table')
    for name in MESSAGES:
        word('message_'+name)
    for name in MESSAGES:
        data=banked_text[name].encode('ascii')
        assert len(data)<=255 and 0 not in data
        label('message_'+name)
        emit(*data,0)
