FIXED_TP_EXAMPLES = [
    {
    "tool_name": "codeql",
    "project_name_with_version": "vim-9.1.1591",
    "function_name": "stuff_yank",
    "rule_id": "cpp/unbounded-write",
    "message": "Multiple 'strcpy' calls with input from environment variables (1–6), read/fgets/fread buffers (7–14), and external sources (15–20) may overflow the destination.",
    "file_path": "src/register.c",
    "sliced_code": "// ========== Sliced Code ==========\n\n    static int\nstuff_yank(int regname, char_u *p)\n{\n    plen = STRLEN(p);\n    if (y_append && y_current->y_array != NULL)\n    {\n\tstring_T    *pp;\n\tchar_u\t    *tmp;\n\tsize_t\t    tmplen;\n\n\tpp = &(y_current->y_array[y_current->y_size - 1]);\n\ttmplen = pp->length + plen;\n\ttmp = alloc(tmplen + 1);\n\tif (tmp == NULL)\n\t{\n\t    vim_free(p);\n\t    return FAIL;\n\t}\n\tSTRCPY(tmp, pp->string);  // The line where the warning is located\n\tSTRCPY(tmp + pp->length, p);\n\tvim_free(p);\n\tvim_free(pp->string);\n\tpp->string = tmp;\n\tpp->length = tmplen;\n    }\n    else\n    {\n\ty_current->y_array[0].string = p;\n\ty_current->y_array[0].length = plen;\n    }\n}\n\n\n// ========== Called Function Definitions ==========\n\n// Macro: STRCPY from src/vim.h (line 1780)\n#define STRCPY(d, s)\t    strcpy((char *)(d), (char *)(s))\n\n// Macro: STRLEN from src/vim.h (line 1779)\n#define STRLEN(s)\t    strlen((char *)(s))\n\n// Function: alloc from src/alloc.c (lines 148-152)\nvoid *\nalloc(size_t size)\n{\n    return lalloc(size, TRUE);\n}\n\n// Function: vim_free from src/alloc.c (lines 608-618)\nvoid\nvim_free(void *x)\n{\n    if (x != NULL && !really_exiting)\n    {\n#ifdef MEM_PROFILE\n\tmem_pre_free(&x);\n#endif\n\tfree(x);\n    }\n}\n\n"
},
    {
    "tool_name": "codeql",
    "project_name_with_version": "git-2.47.1",
    "function_name": "test_ctype__isxdigit",
    "rule_id": "cpp/overflow-buffer",
    "message": "This array indexing operation accesses a negative index -1 on the [array](1).",
    "file_path": "t/unit-tests/ctype.c",
    "sliced_code": "// ========== Sliced Code ==========\n\nvoid test_ctype__isxdigit(void)\n{\n\tTEST_CHAR_CLASS(isxdigit, DIGIT \"abcdefABCDEF\");  // The line where the warning is located\n}\n\n\n// ========== Called Function Definitions ==========\n\n// Macro: TEST_CHAR_CLASS from current file (line 3)\n#define TEST_CHAR_CLASS(class, string) do { \\\n\tsize_t len = ARRAY_SIZE(string) - 1 + \\\n\t\tBUILD_ASSERT_OR_ZERO(ARRAY_SIZE(string) > 0) + \\\n\t\tBUILD_ASSERT_OR_ZERO(sizeof(string[0]) == sizeof(char)); \\\n\tfor (int i = 0; i < 256; i++) { \\\n\t\tint actual = class(i), expect = !!memchr(string, i, len); \\\n\t\tif (actual != expect) \\\n\t\t\tcl_failf(\"0x%02x is classified incorrectly: expected %d, got %d\", \\\n\t\t\t\t i, expect, actual); \\\n\t} \\\n\tcl_assert(!class(EOF)); \\\n} while (0)\n\n"
},
    {
    "tool_name": "csa",
    "project_name_with_version": "ffmpeg-7.0.1",
    "function_name": "avc_parse_nal_units",
    "rule_id": "Dereference of null pointer",
    "message": "Logic error: Dereference of null pointer",
    "file_path": "libavformat/avc.c",
    "sliced_code": "// ========== Sliced Code ==========\n\nstatic int avc_parse_nal_units(AVIOContext *pb, NALUList *list,\n                               const uint8_t *buf_in, int size)\n{\n    const uint8_t *p = buf_in;\n    const uint8_t *end = p + size;\n    nal_start = ff_avc_find_startcode(p, end);\n    for (;;) {\n        const size_t nalu_limit = SIZE_MAX / sizeof(*list->nalus);\n        while (nal_start < end && !*(nal_start++));\n        if (nal_start == end)\n            break;\n        nal_end = ff_avc_find_startcode(nal_start, end);\n        if (pb) {\n            avio_wb32(pb, nal_end - nal_start);\n            avio_write(pb, nal_start, nal_end - nal_start);\n        } else if (list->nb_nalus >= nalu_limit) {  // The line where the warning is located\n            return AVERROR(ERANGE);\n        } else {\n            NALU *tmp = av_fast_realloc(list->nalus, &list->nalus_array_size,\n                                        (list->nb_nalus + 1) * sizeof(*list->nalus));\n            if (!tmp)\n                return AVERROR(ENOMEM);\n            list->nalus = tmp;\n            tmp[list->nb_nalus++] = (NALU){ .offset = nal_start - p,\n                                            .size   = nal_end - nal_start };\n        }\n        size += 4 + nal_end - nal_start;\n        nal_start = nal_end;\n    }\n    return size;\n}\n\n\n// ========== Called Function Definitions ==========\n\n// Macro: AVERROR from libavutil/error.h (line 41)\n#define AVERROR(e) (-(e))   ///< Returns a negative error code from a POSIX error code, to return from library functions.\n\n// Function: av_fast_realloc from libavutil/mem.c (lines 495-523)\nvoid *av_fast_realloc(void *ptr, unsigned int *size, size_t min_size)\n{\n    size_t max_size;\n\n    if (min_size <= *size)\n        return ptr;\n\n    max_size = atomic_load_explicit(&max_alloc_size, memory_order_relaxed);\n    /* *size is an unsigned, so the real maximum is <= UINT_MAX. */\n    max_size = FFMIN(max_size, UINT_MAX);\n\n    if (min_size > max_size) {\n        *size = 0;\n        return NULL;\n    }\n\n    min_size = FFMIN(max_size, FFMAX(min_size + min_size / 16 + 32, min_size));\n\n    ptr = av_realloc(ptr, min_size);\n    /* we could set this to the unmodified min_size but this is safer\n     * if the user lost the ptr and uses NULL now\n     */\n    if (!ptr)\n        min_size = 0;\n\n    *size = min_size;\n\n    return ptr;\n}\n\n// Function: avio_wb32 from libavformat/aviobuf.c (lines 364-370)\nvoid avio_wb32(AVIOContext *s, unsigned int val)\n{\n    avio_w8(s,           val >> 24 );\n    avio_w8(s, (uint8_t)(val >> 16));\n    avio_w8(s, (uint8_t)(val >> 8 ));\n    avio_w8(s, (uint8_t) val       );\n}\n\n// Function: avio_write from libavformat/aviobuf.c (lines 200-220)\nvoid avio_write(AVIOContext *s, const unsigned char *buf, int size)\n{\n    if (size <= 0)\n        return;\n    if (s->direct && !s->update_checksum) {\n        avio_flush(s);\n        writeout(s, buf, size);\n        return;\n    }\n    do {\n        int len = FFMIN(s->buf_end - s->buf_ptr, size);\n        memcpy(s->buf_ptr, buf, len);\n        s->buf_ptr += len;\n\n        if (s->buf_ptr >= s->buf_end)\n            flush_buffer(s);\n\n        buf += len;\n        size -= len;\n    } while (size > 0);\n}\n\n// Function: ff_avc_find_startcode from current file (lines 67-71)\nconst uint8_t *ff_avc_find_startcode(const uint8_t *p, const uint8_t *end){\n    const uint8_t *out = avc_find_startcode_internal(p, end);\n    if(p<out && out<end && !out[-1]) out--;\n    return out;\n}\n\n"
}
]

FIXED_FP_EXAMPLES = [
    {
    "tool_name": "csa",
    "project_name_with_version": "redis-7.0.11",
    "function_name": "cliInitCommandHelpEntry",
    "rule_id": "Dereference of null pointer",
    "message": "Logic error: Dereference of null pointer",
    "file_path": "src/redis-cli.c",
    "sliced_code": "// ========== Sliced Code ==========\n\nstatic helpEntry *cliInitCommandHelpEntry(char *cmdname, char *subcommandname,\n                                          helpEntry *next, redisReply *specs,\n                                          dict *groups) {\n    for (size_t j = 0; j < specs->elements; j += 2) {\n        char *key = specs->element[j]->str;\n        if (!strcmp(key, \"summary\")) {\n            redisReply *reply = specs->element[j + 1];\n            help->org.summary = sdsnew(reply->str);\n        } else if (!strcmp(key, \"since\")) {\n            redisReply *reply = specs->element[j + 1];\n            assert(reply->type == REDIS_REPLY_STRING);\n            help->org.since = sdsnew(reply->str);\n        } else if (!strcmp(key, \"group\")) {\n            redisReply *reply = specs->element[j + 1];\n            assert(reply->type == REDIS_REPLY_STRING);\n            help->org.group = sdsnew(reply->str);  // The line where the warning is located\n            sds group = sdsdup(help->org.group);\n            if (dictAdd(groups, group, NULL) != DICT_OK) {\n                sdsfree(group);\n            }\n        } else if (!strcmp(key, \"arguments\")) {\n            redisReply *args = specs->element[j + 1];\n            assert(args->type == REDIS_REPLY_ARRAY);\n            help->org.params = cliConcatArguments(help->org.params, args, \" \");\n        } else if (!strcmp(key, \"subcommands\")) {\n            redisReply *subcommands = specs->element[j + 1];\n            assert(subcommands->type == REDIS_REPLY_MAP || subcommands->type == REDIS_REPLY_ARRAY);\n            for (size_t i = 0; i < subcommands->elements; i += 2) {\n                assert(subcommands->element[i]->type == REDIS_REPLY_STRING);\n                char *subcommandname = subcommands->element[i]->str;\n                redisReply *subcommand = subcommands->element[i + 1];\n                assert(subcommand->type == REDIS_REPLY_MAP || subcommand->type == REDIS_REPLY_ARRAY);\n                next = cliInitCommandHelpEntry(cmdname, subcommandname, next, subcommand, groups);\n            }\n        }\n    }\n    return next;\n}\n\n\n// ========== Called Function Definitions ==========\n\n// Function: cliConcatArguments from current file (lines 541-549)\nstatic sds cliConcatArguments(sds params, redisReply *arguments, char *separator) {\n    for (size_t j = 0; j < arguments->elements; j++) {\n        params = cliAddArgument(params, arguments->element[j]);\n        if (j != arguments->elements - 1) {\n            params = sdscat(params, separator);\n        }\n    }\n    return params;\n}\n\n// Function: cliInitCommandHelpEntry from current file (lines 671-714)\nstatic helpEntry *cliInitCommandHelpEntry(char *cmdname, char *subcommandname,\n                                          helpEntry *next, redisReply *specs,\n                                          dict *groups) {\n    helpEntry *help = next++;\n    cliFillInCommandHelpEntry(help, cmdname, subcommandname);\n\n    assert(specs->type == REDIS_REPLY_MAP || specs->type == REDIS_REPLY_ARRAY);\n    for (size_t j = 0; j < specs->elements; j += 2) {\n        assert(specs->element[j]->type == REDIS_REPLY_STRING);\n        char *key = specs->element[j]->str;\n        if (!strcmp(key, \"summary\")) {\n            redisReply *reply = specs->element[j + 1];\n            assert(reply->type == REDIS_REPLY_STRING);\n            help->org.summary = sdsnew(reply->str);\n        } else if (!strcmp(key, \"since\")) {\n            redisReply *reply = specs->element[j + 1];\n            assert(reply->type == REDIS_REPLY_STRING);\n            help->org.since = sdsnew(reply->str);\n        } else if (!strcmp(key, \"group\")) {\n            redisReply *reply = specs->element[j + 1];\n            assert(reply->type == REDIS_REPLY_STRING);\n            help->org.group = sdsnew(reply->str);\n            sds group = sdsdup(help->org.group);\n            if (dictAdd(groups, group, NULL) != DICT_OK) {\n                sdsfree(group);\n            }\n        } else if (!strcmp(key, \"arguments\")) {\n            redisReply *args = specs->element[j + 1];\n            assert(args->type == REDIS_REPLY_ARRAY);\n            help->org.params = cliConcatArguments(help->org.params, args, \" \");\n        } else if (!strcmp(key, \"subcommands\")) {\n            redisReply *subcommands = specs->element[j + 1];\n            assert(subcommands->type == REDIS_REPLY_MAP || subcommands->type == REDIS_REPLY_ARRAY);\n            for (size_t i = 0; i < subcommands->elements; i += 2) {\n                assert(subcommands->element[i]->type == REDIS_REPLY_STRING);\n                char *subcommandname = subcommands->element[i]->str;\n                redisReply *subcommand = subcommands->element[i + 1];\n                assert(subcommand->type == REDIS_REPLY_MAP || subcommand->type == REDIS_REPLY_ARRAY);\n                next = cliInitCommandHelpEntry(cmdname, subcommandname, next, subcommand, groups);\n            }\n        }\n    }\n    return next;\n}\n\n// Function: dictAdd from src/dict.c (lines 300-307)\nint dictAdd(dict *d, void *key, void *val)\n{\n    dictEntry *entry = dictAddRaw(d,key,NULL);\n\n    if (!entry) return DICT_ERR;\n    dictSetVal(d, entry, val);\n    return DICT_OK;\n}\n\n// Function: sdsdup from src/sds.c (lines 189-191)\nsds sdsdup(const sds s) {\n    return sdsnewlen(s, sdslen(s));\n}\n\n// Function: sdsfree from src/sds.c (lines 194-197)\nvoid sdsfree(sds s) {\n    if (s == NULL) return;\n    s_free((char*)s-sdsHdrSize(s[-1]));\n}\n\n// Function: sdsnew from src/sds.c (lines 183-186)\nsds sdsnew(const char *init) {\n    size_t initlen = (init == NULL) ? 0 : strlen(init);\n    return sdsnewlen(init, initlen);\n}\n\n"
},
    {
    "tool_name": "codeql",
    "project_name_with_version": "ffmpeg-7.1.1",
    "function_name": "ff_inlink_consume_frame",
    "rule_id": "cpp/inconsistent-null-check",
    "message": "The result of this call to ff_framequeue_peek is not checked for null, but 75% of calls to ff_framequeue_peek check for null.",
    "file_path": "libavfilter/avfilter.c",
    "sliced_code": "// ========== Sliced Code ==========\n\nint ff_inlink_consume_frame(AVFilterLink *link, AVFrame **rframe)\n{\n    FilterLinkInternal * const li = ff_link_internal(link);\n    if (!ff_inlink_check_available_frame(link))\n        return 0;\n    if (li->fifo.samples_skipped) {\n        frame = ff_framequeue_peek(&li->fifo, 0);  // The line where the warning is located\n        return ff_inlink_consume_samples(link, frame->nb_samples, frame->nb_samples, rframe);\n    }\n    frame = ff_framequeue_take(&li->fifo);\n    consume_update(li, frame);\n    *rframe = frame;\n}\n\n\n// ========== Called Function Definitions ==========\n\n// Function: consume_update from current file (lines 1440-1449)\nstatic void consume_update(FilterLinkInternal *li, const AVFrame *frame)\n{\n    AVFilterLink *const link = &li->l.pub;\n    update_link_current_pts(li, frame->pts);\n    ff_inlink_process_commands(link, frame);\n    if (link == link->dst->inputs[0])\n        link->dst->is_disabled = !ff_inlink_evaluate_timeline_at_frame(link, frame);\n    li->l.frame_count_out++;\n    li->l.sample_count_out += frame->nb_samples;\n}\n\n// Function: ff_framequeue_peek from libavfilter/framequeue.c (lines 115-124)\nAVFrame *ff_framequeue_peek(FFFrameQueue *fq, size_t idx)\n{\n    FFFrameBucket *b;\n\n    check_consistency(fq);\n    av_assert1(idx < fq->queued);\n    b = bucket(fq, idx);\n    check_consistency(fq);\n    return b->frame;\n}\n\n// Function: ff_framequeue_take from libavfilter/framequeue.c (lines 98-113)\nAVFrame *ff_framequeue_take(FFFrameQueue *fq)\n{\n    FFFrameBucket *b;\n\n    check_consistency(fq);\n    av_assert1(fq->queued);\n    b = bucket(fq, 0);\n    fq->queued--;\n    fq->tail++;\n    fq->tail &= fq->allocated - 1;\n    fq->total_frames_tail++;\n    fq->total_samples_tail += b->frame->nb_samples;\n    fq->samples_skipped = 0;\n    check_consistency(fq);\n    return b->frame;\n}\n\n// Function: ff_inlink_check_available_frame from current file (lines 1420-1424)\nint ff_inlink_check_available_frame(AVFilterLink *link)\n{\n    FilterLinkInternal * const li = ff_link_internal(link);\n    return ff_framequeue_queued_frames(&li->fifo) > 0;\n}\n\n// Function: ff_inlink_consume_samples from current file (lines 1471-1490)\nint ff_inlink_consume_samples(AVFilterLink *link, unsigned min, unsigned max,\n                            AVFrame **rframe)\n{\n    FilterLinkInternal * const li = ff_link_internal(link);\n    AVFrame *frame;\n    int ret;\n\n    av_assert1(min);\n    *rframe = NULL;\n    if (!ff_inlink_check_available_samples(link, min))\n        return 0;\n    if (li->status_in)\n        min = FFMIN(min, ff_framequeue_queued_samples(&li->fifo));\n    ret = take_samples(li, min, max, &frame);\n    if (ret < 0)\n        return ret;\n    consume_update(li, frame);\n    *rframe = frame;\n    return 1;\n}\n\n// Function: ff_link_internal from libavfilter/avfilter_internal.h (lines 90-93)\nstatic inline FilterLinkInternal *ff_link_internal(AVFilterLink *link)\n{\n    return (FilterLinkInternal*)link;\n}\n\n"
},
    {
    "tool_name": "csa",
    "project_name_with_version": "musl-1.2.1",
    "function_name": "tre_tnfa_run_backtrack",
    "rule_id": "Dereference of null pointer",
    "message": "Logic error: Dereference of null pointer",
    "file_path": "src/regex/regexec.c",
    "sliced_code": "// ========== Sliced Code ==========\n\nstatic reg_errcode_t\ntre_tnfa_run_backtrack(const tre_tnfa_t *tnfa, const void *string,\n\t\t       regoff_t *match_tags, int eflags, regoff_t *match_end_ofs)\n{\n  tre_char_t prev_c = 0, next_c = 0;\n  const char *str_byte = string;\n  regoff_t pos_add_next = 1;\n  int reg_notbol = eflags & REG_NOTBOL;\n  int reg_noteol = eflags & REG_NOTEOL;\n  int reg_newline = tnfa->cflags & REG_NEWLINE;\n  regoff_t pos_start = -1;\n  regoff_t match_eo = -1;\n  regoff_t *tags = NULL;\n  int *states_seen = NULL;\n  tre_mem_t mem = tre_bt_mem_new();\n  regmatch_t *pmatch = NULL;\n  if (!mem)\n    return REG_ESPACE;\n  stack = tre_bt_mem_alloc(mem, sizeof(*stack));\n  stack->prev = NULL;\n  stack->next = NULL;\n  if (tnfa->num_tags)\n    {\n      tags = xmalloc(sizeof(*tags) * tnfa->num_tags);\n    }\n  if (tnfa->num_submatches)\n    {\n      pmatch = xmalloc(sizeof(*pmatch) * tnfa->num_submatches);\n    }\n  if (tnfa->num_states)\n    {\n      states_seen = xmalloc(sizeof(*states_seen) * tnfa->num_states);\n    }\n    for (i = 0; i < tnfa->num_tags; i++)\n\ttags[i] = -1;\n\tif (match_tags)\n\t  match_tags[i] = -1;\n    for (i = 0; i < tnfa->num_states; i++)\n      states_seen[i] = 0;\n  state = NULL;\n  pos = pos_start;\n  GET_NEXT_WCHAR();\n  pos_start = pos;\n  next_c_start = next_c;\n  str_byte_start = str_byte;\n  next_tags = NULL;\n  for (trans_i = tnfa->initial; trans_i->state; trans_i++)\n    {\n      if (state == NULL)\n\t{\n\t  state = trans_i->state;\n\t  next_tags = trans_i->tags;\n\t}\n      else\n\t{\n\t  BT_STACK_PUSH(pos, str_byte, 0, trans_i->state,\n\t  {\n\t    int *tmp = trans_i->tags;\n\t    if (tmp)\n\t      while (*tmp >= 0)\n\t\tstack->item.tags[*tmp++] = pos;\n\t  }\n\t}\n    }\n  if (next_tags)\n    for (; *next_tags >= 0; next_tags++)\n      tags[*next_tags] = pos;\n  if (state == NULL)\n    goto backtrack;\n  while (1)\n    {\n      if (state == tnfa->final)\n\t{\n\t  if (match_eo < pos\n\t      || (match_eo == pos\n\t\t  && match_tags\n\t\t  && tre_tag_order(tnfa->num_tags, tnfa->tag_directions,\n\t\t\t\t   tags, match_tags)))\n\t    {\n\t      match_eo = pos;\n\t      if (match_tags)\n\t\tfor (i = 0; i < tnfa->num_tags; i++)\n\t\t  match_tags[i] = tags[i];\n\t    }\n\t}\n      empty_br_match = 0;\n      trans_i = state;\n      if (trans_i->state && trans_i->assertions & ASSERT_BACKREF)\n\t{\n\t  int bt = trans_i->u.backref;\n\t  tre_fill_pmatch(bt + 1, pmatch, tnfa->cflags & ~REG_NOSUB,\n\t  so = pmatch[bt].rm_so;\n\t  eo = pmatch[bt].rm_eo;\n\t  bt_len = eo - so;\n\t  result = strncmp((const char*)string + so, str_byte - 1,\n\t\t\t\t (size_t)bt_len);\n\t  if (result == 0)\n\t    {\n\t      if (bt_len == 0)\n\t\tempty_br_match = 1;\n\t      states_seen[trans_i->state_id] = empty_br_match;\n\t      str_byte += bt_len - 1;\n\t      pos += bt_len - 1;\n\t      GET_NEXT_WCHAR();\n\t    }\n\t}\n      else\n\t{\n\t  if (next_c == L'\\0')\n\t\tgoto backtrack;\n\t  GET_NEXT_WCHAR();\n\t}\n      next_state = NULL;\n      for (trans_i = state; trans_i->state; trans_i++)\n\t{\n\t  if (trans_i->code_min <= (tre_cint_t)prev_c\n\t      && trans_i->code_max >= (tre_cint_t)prev_c)\n\t    {\n\t      if (next_state == NULL)\n\t\t{\n\t\t  next_state = trans_i->state;\n\t\t  next_tags = trans_i->tags;\n\t\t}\n\t      else\n\t\t{\n\t\t  BT_STACK_PUSH(pos, str_byte, 0, trans_i->state,\n\t\t  {\n\t\t    for (tmp = trans_i->tags; tmp && *tmp >= 0; tmp++)\n\t\t      stack->item.tags[*tmp] = pos;\n\t\t  }\n\t\t}\n\t    }\n\t}\n      if (next_state != NULL)\n\t{\n\t  /* Matching transitions were found.  Take the first one. */\n\t  state = next_state;\n\n\t  /* Update the tag values. */\n\t  if (next_tags)\n\t    while (*next_tags >= 0)\n\t      tags[*next_tags++] = pos;  // The line where the warning is located\n\t}\n      else\n\t{\n\t  if (stack->prev)\n\t      if (stack->item.state->assertions & ASSERT_BACKREF)\n\t\t  states_seen[stack->item.state_id] = 0;\n\t      BT_STACK_POP();\n\t  else if (match_eo < 0)\n\t      next_c = next_c_start;\n\t      str_byte = str_byte_start;\n\t}\n    }\n  ret = match_eo >= 0 ? REG_OK : REG_NOMATCH;\n  *match_end_ofs = match_eo;\n  tre_bt_mem_destroy(mem);\n#ifndef TRE_USE_ALLOCA\n  if (tags)\n    xfree(tags);\n  if (pmatch)\n    xfree(pmatch);\n  if (states_seen)\n    xfree(states_seen);\n#endif /* !TRE_USE_ALLOCA */\n  return ret;\n}\n\n\n// ========== Called Function Definitions ==========\n\n// Macro: BT_STACK_POP from current file (line 573)\n#define BT_STACK_POP()\t\t\t\t\t\t\t      \\\n  do\t\t\t\t\t\t\t\t\t      \\\n    {\t\t\t\t\t\t\t\t\t      \\\n      int i;\t\t\t\t\t\t\t\t      \\\n      assert(stack->prev);\t\t\t\t\t\t      \\\n      pos = stack->item.pos;\t\t\t\t\t\t      \\\n      str_byte = stack->item.str_byte;\t\t\t\t\t      \\\n      state = stack->item.state;\t\t\t\t\t      \\\n      next_c = stack->item.next_c;\t\t\t\t\t      \\\n      for (i = 0; i < tnfa->num_tags; i++)\t\t\t\t      \\\n\ttags[i] = stack->item.tags[i];\t\t\t\t\t      \\\n      BT_STACK_MBSTATE_OUT;\t\t\t\t\t\t      \\\n      stack = stack->prev;\t\t\t\t\t\t      \\\n    }\t\t\t\t\t\t\t\t\t      \\\n  while (0)\n\n// Macro: BT_STACK_PUSH from current file (line 523)\n#define BT_STACK_PUSH(_pos, _str_byte, _str_wide, _state, _state_id, _next_c, _tags, _mbstate) \\\n  do\t\t\t\t\t\t\t\t\t      \\\n    {\t\t\t\t\t\t\t\t\t      \\\n      int i;\t\t\t\t\t\t\t\t      \\\n      if (!stack->next)\t\t\t\t\t\t\t      \\\n\t{\t\t\t\t\t\t\t\t      \\\n\t  tre_backtrack_t s;\t\t\t\t\t\t      \\\n\t  s = tre_bt_mem_alloc(mem, sizeof(*s));\t\t\t      \\\n\t  if (!s)\t\t\t\t\t\t\t      \\\n\t    {\t\t\t\t\t\t\t\t      \\\n\t      tre_bt_mem_destroy(mem);\t\t\t\t\t      \\\n\t      if (tags)\t\t\t\t\t\t\t      \\\n\t\txfree(tags);\t\t\t\t\t\t      \\\n\t      if (pmatch)\t\t\t\t\t\t      \\\n\t\txfree(pmatch);\t\t\t\t\t\t      \\\n\t      if (states_seen)\t\t\t\t\t\t      \\\n\t\txfree(states_seen);\t\t\t\t\t      \\\n\t      return REG_ESPACE;\t\t\t\t\t      \\\n\t    }\t\t\t\t\t\t\t\t      \\\n\t  s->prev = stack;\t\t\t\t\t\t      \\\n\t  s->next = NULL;\t\t\t\t\t\t      \\\n\t  s->item.tags = tre_bt_mem_alloc(mem,\t\t\t\t      \\\n\t\t\t\t\t  sizeof(*tags) * tnfa->num_tags);    \\\n\t  if (!s->item.tags)\t\t\t\t\t\t      \\\n\t    {\t\t\t\t\t\t\t\t      \\\n\t      tre_bt_mem_destroy(mem);\t\t\t\t\t      \\\n\t      if (tags)\t\t\t\t\t\t\t      \\\n\t\txfree(tags);\t\t\t\t\t\t      \\\n\t      if (pmatch)\t\t\t\t\t\t      \\\n\t\txfree(pmatch);\t\t\t\t\t\t      \\\n\t      if (states_seen)\t\t\t\t\t\t      \\\n\t\txfree(states_seen);\t\t\t\t\t      \\\n\t      return REG_ESPACE;\t\t\t\t\t      \\\n\t    }\t\t\t\t\t\t\t\t      \\\n\t  stack->next = s;\t\t\t\t\t\t      \\\n\t  stack = s;\t\t\t\t\t\t\t      \\\n\t}\t\t\t\t\t\t\t\t      \\\n      else\t\t\t\t\t\t\t\t      \\\n\tstack = stack->next;\t\t\t\t\t\t      \\\n      stack->item.pos = (_pos);\t\t\t\t\t\t      \\\n      stack->item.str_byte = (_str_byte);\t\t\t\t      \\\n      stack->item.state = (_state);\t\t\t\t\t      \\\n      stack->item.state_id = (_state_id);\t\t\t\t      \\\n      stack->item.next_c = (_next_c);\t\t\t\t\t      \\\n      for (i = 0; i < tnfa->num_tags; i++)\t\t\t\t      \\\n\tstack->item.tags[i] = (_tags)[i];\t\t\t\t      \\\n      BT_STACK_MBSTATE_IN;\t\t\t\t\t\t      \\\n    }\t\t\t\t\t\t\t\t\t      \\\n  while (0)\n\n// Macro: GET_NEXT_WCHAR from current file (line 53)\n#define GET_NEXT_WCHAR() do {                                                 \\\n    prev_c = next_c; pos += pos_add_next;                                     \\\n    if ((pos_add_next = mbtowc(&next_c, str_byte, MB_LEN_MAX)) <= 0) {        \\\n        if (pos_add_next < 0) { ret = REG_NOMATCH; goto error_exit; }         \\\n        else pos_add_next++;                                                  \\\n    }                                                                         \\\n    str_byte += pos_add_next;                                                 \\\n  } while (0)\n\n// Function: tre_fill_pmatch from current file (lines 929-988)\nstatic void\ntre_fill_pmatch(size_t nmatch, regmatch_t pmatch[], int cflags,\n\t\tconst tre_tnfa_t *tnfa, regoff_t *tags, regoff_t match_eo)\n{\n  tre_submatch_data_t *submatch_data;\n  unsigned int i, j;\n  int *parents;\n\n  i = 0;\n  if (match_eo >= 0 && !(cflags & REG_NOSUB))\n    {\n      /* Construct submatch offsets from the tags. */\n      submatch_data = tnfa->submatch_data;\n      while (i < tnfa->num_submatches && i < nmatch)\n\t{\n\t  if (submatch_data[i].so_tag == tnfa->end_tag)\n\t    pmatch[i].rm_so = match_eo;\n\t  else\n\t    pmatch[i].rm_so = tags[submatch_data[i].so_tag];\n\n\t  if (submatch_data[i].eo_tag == tnfa->end_tag)\n\t    pmatch[i].rm_eo = match_eo;\n\t  else\n\t    pmatch[i].rm_eo = tags[submatch_data[i].eo_tag];\n\n\t  /* If either of the endpoints were not used, this submatch\n\t     was not part of the match. */\n\t  if (pmatch[i].rm_so == -1 || pmatch[i].rm_eo == -1)\n\t    pmatch[i].rm_so = pmatch[i].rm_eo = -1;\n\n\t  i++;\n\t}\n      /* Reset all submatches that are not within all of their parent\n\t submatches. */\n      i = 0;\n      while (i < tnfa->num_submatches && i < nmatch)\n\t{\n\t  if (pmatch[i].rm_eo == -1)\n\t    assert(pmatch[i].rm_so == -1);\n\t  assert(pmatch[i].rm_so <= pmatch[i].rm_eo);\n\n\t  parents = submatch_data[i].parents;\n\t  if (parents != NULL)\n\t    for (j = 0; parents[j] >= 0; j++)\n\t      {\n\t\tif (pmatch[i].rm_so < pmatch[parents[j]].rm_so\n\t\t    || pmatch[i].rm_eo > pmatch[parents[j]].rm_eo)\n\t\t  pmatch[i].rm_so = pmatch[i].rm_eo = -1;\n\t      }\n\t  i++;\n\t}\n    }\n\n  while (i < nmatch)\n    {\n      pmatch[i].rm_so = -1;\n      pmatch[i].rm_eo = -1;\n      i++;\n    }\n}\n\n// Function: tre_tag_order from current file (lines 98-122)\nstatic int\ntre_tag_order(int num_tags, tre_tag_direction_t *tag_directions,\n\t      regoff_t *t1, regoff_t *t2)\n{\n  int i;\n  for (i = 0; i < num_tags; i++)\n    {\n      if (tag_directions[i] == TRE_TAG_MINIMIZE)\n\t{\n\t  if (t1[i] < t2[i])\n\t    return 1;\n\t  if (t1[i] > t2[i])\n\t    return 0;\n\t}\n      else\n\t{\n\t  if (t1[i] > t2[i])\n\t    return 1;\n\t  if (t1[i] < t2[i])\n\t    return 0;\n\t}\n    }\n  /*  assert(0);*/\n  return 0;\n}\n\n"
}
]



def build_fixed_fewshot_prompt(target):
    """固定示例 few-shot：所有目标共用 FIXED_TP_EXAMPLES / FIXED_FP_EXAMPLES，
    不做规则过滤、不做语义检索。"""

    def format_example(example, label_name):
        return f"""
[{label_name} EXAMPLE]
Tool: {example['tool_name']}
Project_Name_with_Version: {example['project_name_with_version']}
Function: {example['function_name']}
Rule: {example['rule_id']}
Message: {example['message']}
File_Path: {example['file_path']}
Context:
{example['sliced_code']}
"""

    tp_text = "\n".join([format_example(e, "TP") for e in FIXED_TP_EXAMPLES])
    fp_text = "\n".join([format_example(e, "FP") for e in FIXED_FP_EXAMPLES])

    prompt = f"""
You are an expert in actionable warning identification.

Your task is to determine whether a warning is:
- TP (True Positive)
- FP (False Positive)

You MUST follow the output format strictly.

----------------------------------
Reference TP examples:
{tp_text}

----------------------------------
Reference FP examples:
{fp_text}

----------------------------------
Target Warning:

Tool: {target['tool_name']}
Project_Name_with_Version: {target['project_name_with_version']}
Function: {target['function_name']}
Rule: {target['rule_id']}
Message: {target['message']}
File_Path: {target['file_path']}
Context:
{target['sliced_code']}

----------------------------------

Please analyze step by step and output in the following format:

Final Answer: <TP or FP>
Reason: <brief explanation>

DO NOT output anything else.
"""

    return prompt


def build_prompt(target, tp_examples=None, fp_examples=None):
    if not tp_examples and not fp_examples:
        return build_zero_shot_prompt(target)

    def format_example(example, label_name):
        return f"""
[{label_name} EXAMPLE]
Tool: {example['tool_name']}
Project_Name_with_Version: {example['project_name_with_version']}
Function: {example['function_name']}
Rule: {example['rule_id']}
Message: {example['message']}
File_Path: {example['file_path']}
Context:
{example['sliced_code']}
"""

    tp_text = "\n".join([format_example(e, "TP") for e in tp_examples])
    fp_text = "\n".join([format_example(e, "FP") for e in fp_examples])

    prompt = f"""
You are an expert in actionable warning identification.

Your task is to determine whether a warning is:
- TP (True Positive)
- FP (False Positive)

You MUST follow the output format strictly.

----------------------------------
Reference TP examples:
{tp_text}

----------------------------------
Reference FP examples:
{fp_text}

----------------------------------
Target Warning:

Tool: {target['tool_name']}
Project_Name_with_Version: {target['project_name_with_version']}
Function: {target['function_name']}
Rule: {target['rule_id']}
Message: {target['message']}
File_Path: {target['file_path']}
Context:
{target['sliced_code']}

----------------------------------

Please analyze step by step and output in the following format:

Final Answer: <TP or FP>
Reason: <brief explanation>

DO NOT output anything else.
"""

    return prompt


def build_zero_shot_prompt(target):

    prompt = f"""
You are an expert in actionable warning identification.

Your task is to determine whether a warning is:
- TP (True Positive)
- FP (False Positive)

You MUST follow the output format strictly.

----------------------------------
Target Warning:

Tool: {target['tool_name']}
Project_Name_with_Version: {target['project_name_with_version']}
Function: {target['function_name']}
Rule: {target['rule_id']}
Message: {target['message']}
File_Path: {target['file_path']}
Context:
{target['sliced_code']}

----------------------------------

Please classify the target warning as TP or FP.

Output in the following format:

Final Answer: <TP or FP>
Reason: <brief explanation>

DO NOT output anything else.
"""

    return prompt


def build_cot_prompt(target):

    prompt = f"""
You are an expert in actionable warning identification.

Your task is to determine whether a warning is:
- TP (True Positive)
- FP (False Positive)

You MUST follow the output format strictly.

----------------------------------
Target Warning:

Tool: {target['tool_name']}
Project_Name_with_Version: {target['project_name_with_version']}
Function: {target['function_name']}
Rule: {target['rule_id']}
Message: {target['message']}
File_Path: {target['file_path']}
Context:
{target['sliced_code']}

----------------------------------

Please analyze the target warning step by step:

1. Understand the warning message and the reported issue.
2. Examine the relevant source code context.
3. Determine whether the reported issue can actually occur in the program.
4. Analyze the relevant control flow and data flow.
5. Decide whether the warning is a true positive or a false positive.

Finally, output in the following format:

Final Answer: <TP or FP>
Reason: <brief explanation>

DO NOT output anything else.
"""

    return prompt
