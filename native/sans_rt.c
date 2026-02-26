
// SansScript Runtime Library - compiled to extract machine code bytes
// All functions use SysV AMD64 calling convention
// Strings: pointer to {uint64_t len; char data[]}
// Lists: pointer to {uint64_t cap; uint64_t len; uint64_t* data}
// No libc dependency - direct syscalls only

typedef unsigned long uint64_t;
typedef long int64_t;
typedef unsigned char uint8_t;

static long syscall1(long nr, long a1) {
    long ret;
    __asm__ volatile("syscall" : "=a"(ret) : "a"(nr), "D"(a1) : "rcx", "r11", "memory");
    return ret;
}
static long syscall3(long nr, long a1, long a2, long a3) {
    long ret;
    __asm__ volatile("syscall" : "=a"(ret) : "a"(nr), "D"(a1), "S"(a2), "d"(a3) : "rcx", "r11", "memory");
    return ret;
}
static long syscall6(long nr, long a1, long a2, long a3, long a4, long a5, long a6) {
    long ret;
    register long r10 __asm__("r10") = a4;
    register long r8  __asm__("r8")  = a5;
    register long r9  __asm__("r9")  = a6;
    __asm__ volatile("syscall" : "=a"(ret) : "a"(nr), "D"(a1), "S"(a2), "d"(a3), "r"(r10), "r"(r8), "r"(r9) : "rcx", "r11", "memory");
    return ret;
}

// mmap-based allocator
static char *alloc_base = 0;
static uint64_t alloc_used = 0;
static uint64_t alloc_cap = 0;

void *rt_alloc(uint64_t size) {
    // Align to 8 bytes
    size = (size + 7) & ~7UL;
    if (alloc_used + size > alloc_cap) {
        uint64_t need = alloc_used + size;
        uint64_t newcap = alloc_cap == 0 ? 1048576 : alloc_cap;
        while (newcap < need) newcap *= 2;
        char *p = (char*)syscall6(9, 0, newcap, 3, 34, -1, 0); // mmap
        if ((long)p < 0) syscall1(60, 99); // exit on fail
        // Copy old data
        if (alloc_base && alloc_used > 0) {
            for (uint64_t i = 0; i < alloc_used; i++) p[i] = alloc_base[i];
            // munmap old
            syscall6(11, (long)alloc_base, alloc_cap, 0, 0, 0, 0);
        }
        alloc_base = p;
        alloc_cap = newcap;
    }
    void *ret = alloc_base + alloc_used;
    alloc_used += size;
    return ret;
}

// --- Exit ---
void rt_exit(int64_t code) {
    syscall1(60, code);
}

// --- Print integer ---
void rt_print_int(int64_t val) {
    char buf[24];
    int neg = 0;
    uint64_t v;
    if (val < 0) { neg = 1; v = -val; } else { v = val; }
    int pos = 23;
    if (v == 0) { buf[pos--] = '0'; }
    else { while (v > 0) { buf[pos--] = '0' + (v % 10); v /= 10; } }
    if (neg) buf[pos--] = '-';
    pos++;
    syscall3(1, 1, (long)(buf + pos), 24 - pos);
}

// --- Print string ---
void rt_print_str(char *s) {
    // s points to {len(8), data...}
    uint64_t len = *(uint64_t*)s;
    syscall3(1, 1, (long)(s + 8), len);
}

// --- Print newline ---
void rt_print_nl(void) {
    char nl = '\n';
    syscall3(1, 1, (long)&nl, 1);
}

// --- String allocation ---
static char *str_new(const char *data, uint64_t len) {
    char *s = (char*)rt_alloc(8 + len);
    *(uint64_t*)s = len;
    for (uint64_t i = 0; i < len; i++) s[8+i] = data[i];
    return s;
}

// --- String concat ---
char *rt_str_concat(char *a, char *b) {
    uint64_t la = *(uint64_t*)a;
    uint64_t lb = *(uint64_t*)b;
    char *s = (char*)rt_alloc(8 + la + lb);
    *(uint64_t*)s = la + lb;
    for (uint64_t i = 0; i < la; i++) s[8+i] = a[8+i];
    for (uint64_t i = 0; i < lb; i++) s[8+la+i] = b[8+i];
    return s;
}

// --- String equality ---
int64_t rt_str_eq(char *a, char *b) {
    uint64_t la = *(uint64_t*)a;
    uint64_t lb = *(uint64_t*)b;
    if (la != lb) return 0;
    for (uint64_t i = 0; i < la; i++) {
        if (a[8+i] != b[8+i]) return 0;
    }
    return 1;
}

// --- String length (returns byte count) ---
int64_t rt_str_len(char *s) {
    return *(uint64_t*)s;
}

// --- Char code (UTF-8 decode at byte position) ---
int64_t rt_str_charcode(char *s, int64_t idx) {
    uint64_t len = *(uint64_t*)s;
    if (idx < 0 || (uint64_t)idx >= len) return -1;
    uint8_t *data = (uint8_t*)(s + 8);
    uint8_t b = data[idx];
    if (b < 0x80) return b;
    if ((b & 0xE0) == 0xC0 && idx + 1 < (int64_t)len)
        return ((b & 0x1F) << 6) | (data[idx+1] & 0x3F);
    if ((b & 0xF0) == 0xE0 && idx + 2 < (int64_t)len)
        return ((b & 0x0F) << 12) | ((data[idx+1] & 0x3F) << 6) | (data[idx+2] & 0x3F);
    if ((b & 0xF8) == 0xF0 && idx + 3 < (int64_t)len)
        return ((b & 0x07) << 18) | ((data[idx+1] & 0x3F) << 12) | ((data[idx+2] & 0x3F) << 6) | (data[idx+3] & 0x3F);
    return b;
}

// --- Char from code (UTF-8 encode) ---
char *rt_str_fromcharcode(int64_t code) {
    char buf[4];
    int len = 0;
    if (code < 0) code = 0;
    if (code <= 0x7F) { buf[0] = code; len = 1; }
    else if (code <= 0x7FF) { buf[0] = 0xC0 | (code >> 6); buf[1] = 0x80 | (code & 0x3F); len = 2; }
    else if (code <= 0xFFFF) { buf[0] = 0xE0 | (code >> 12); buf[1] = 0x80 | ((code >> 6) & 0x3F); buf[2] = 0x80 | (code & 0x3F); len = 3; }
    else { buf[0] = 0xF0 | (code >> 18); buf[1] = 0x80 | ((code >> 12) & 0x3F); buf[2] = 0x80 | ((code >> 6) & 0x3F); buf[3] = 0x80 | (code & 0x3F); len = 4; }
    return str_new(buf, len);
}

// --- Substring ---
char *rt_str_substr(char *s, int64_t start, int64_t end) {
    uint64_t len = *(uint64_t*)s;
    if (start < 0) start = 0;
    if ((uint64_t)end > len) end = len;
    if (start >= end) return str_new("", 0);
    return str_new(s + 8 + start, end - start);
}

// --- String find ---
int64_t rt_str_find(char *haystack, char *needle) {
    uint64_t hlen = *(uint64_t*)haystack;
    uint64_t nlen = *(uint64_t*)needle;
    if (nlen == 0) return 0;
    if (nlen > hlen) return -1;
    for (uint64_t i = 0; i <= hlen - nlen; i++) {
        int match = 1;
        for (uint64_t j = 0; j < nlen; j++) {
            if (haystack[8+i+j] != needle[8+j]) { match = 0; break; }
        }
        if (match) return i;
    }
    return -1;
}

// --- String split ---
char *rt_str_split(char *s, char *delim) {
    // Returns a list of strings
    uint64_t slen = *(uint64_t*)s;
    uint64_t dlen = *(uint64_t*)delim;
    // Create list
    char *list = (char*)rt_alloc(24); // cap, len, data_ptr
    uint64_t cap = 16;
    uint64_t len = 0;
    char **data = (char**)rt_alloc(cap * 8);
    *(uint64_t*)list = cap;
    *(uint64_t*)(list+8) = 0;
    *(uint64_t*)(list+16) = (uint64_t)data;

    uint64_t start = 0;
    if (dlen == 0) {
        // Split each byte
        for (uint64_t i = 0; i < slen; i++) {
            char *part = str_new(s + 8 + i, 1);
            if (len >= cap) {
                cap *= 2;
                char **nd = (char**)rt_alloc(cap * 8);
                for (uint64_t k = 0; k < len; k++) nd[k] = data[k];
                data = nd;
                *(uint64_t*)list = cap;
                *(uint64_t*)(list+16) = (uint64_t)data;
            }
            data[len++] = part;
        }
    } else {
        for (uint64_t i = 0; i + dlen <= slen; i++) {
            int match = 1;
            for (uint64_t j = 0; j < dlen; j++) {
                if (s[8+i+j] != delim[8+j]) { match = 0; break; }
            }
            if (match) {
                char *part = str_new(s + 8 + start, i - start);
                if (len >= cap) {
                    cap *= 2;
                    char **nd = (char**)rt_alloc(cap * 8);
                    for (uint64_t k = 0; k < len; k++) nd[k] = data[k];
                    data = nd;
                    *(uint64_t*)list = cap;
                    *(uint64_t*)(list+16) = (uint64_t)data;
                }
                data[len++] = part;
                i += dlen - 1;
                start = i + 1;
            }
        }
        // Last part
        char *part = str_new(s + 8 + start, slen - start);
        if (len >= cap) {
            cap *= 2;
            char **nd = (char**)rt_alloc(cap * 8);
            for (uint64_t k = 0; k < len; k++) nd[k] = data[k];
            data = nd;
            *(uint64_t*)list = cap;
            *(uint64_t*)(list+16) = (uint64_t)data;
        }
        data[len++] = part;
    }
    *(uint64_t*)(list+8) = len;
    return list;
}

// --- Int to string ---
char *rt_int_to_str(int64_t val) {
    char buf[24];
    int neg = 0;
    uint64_t v;
    if (val < 0) { neg = 1; v = -val; } else { v = val; }
    int pos = 23;
    if (v == 0) { buf[pos--] = '0'; }
    else { while (v > 0) { buf[pos--] = '0' + (v % 10); v /= 10; } }
    if (neg) buf[pos--] = '-';
    pos++;
    return str_new(buf + pos, 24 - pos);
}

// --- String to int ---
int64_t rt_str_to_int(char *s) {
    uint64_t len = *(uint64_t*)s;
    char *data = s + 8;
    int64_t result = 0;
    int neg = 0;
    uint64_t i = 0;
    if (len > 0 && data[0] == '-') { neg = 1; i = 1; }
    for (; i < len; i++) {
        char c = data[i];
        if (c >= '0' && c <= '9') result = result * 10 + (c - '0');
    }
    return neg ? -result : result;
}

// --- List operations ---
char *rt_list_new(void) {
    char *list = (char*)rt_alloc(24);
    uint64_t cap = 8;
    uint64_t *data = (uint64_t*)rt_alloc(cap * 8);
    *(uint64_t*)list = cap;
    *(uint64_t*)(list+8) = 0;
    *(uint64_t*)(list+16) = (uint64_t)data;
    return list;
}

void rt_list_append(char *list, uint64_t val) {
    uint64_t cap = *(uint64_t*)list;
    uint64_t len = *(uint64_t*)(list+8);
    uint64_t *data = (uint64_t*)(*(uint64_t*)(list+16));
    if (len >= cap) {
        cap *= 2;
        uint64_t *nd = (uint64_t*)rt_alloc(cap * 8);
        for (uint64_t i = 0; i < len; i++) nd[i] = data[i];
        data = nd;
        *(uint64_t*)list = cap;
        *(uint64_t*)(list+16) = (uint64_t)data;
    }
    data[len] = val;
    *(uint64_t*)(list+8) = len + 1;
}

uint64_t rt_list_get(char *list, int64_t idx) {
    uint64_t len = *(uint64_t*)(list+8);
    if (idx < 0 || (uint64_t)idx >= len) return 0;
    uint64_t *data = (uint64_t*)(*(uint64_t*)(list+16));
    return data[idx];
}

void rt_list_set(char *list, int64_t idx, uint64_t val) {
    uint64_t len = *(uint64_t*)(list+8);
    if (idx < 0 || (uint64_t)idx >= len) return;
    uint64_t *data = (uint64_t*)(*(uint64_t*)(list+16));
    data[idx] = val;
}

int64_t rt_list_len(char *list) {
    return *(uint64_t*)(list+8);
}

// --- File read ---
char *rt_file_read(char *path_str) {
    uint64_t plen = *(uint64_t*)path_str;
    // Need null-terminated path
    char *path = (char*)rt_alloc(plen + 1);
    for (uint64_t i = 0; i < plen; i++) path[i] = path_str[8+i];
    path[plen] = 0;
    // open
    long fd = syscall3(2, (long)path, 0, 0); // O_RDONLY
    if (fd < 0) return str_new("", 0);
    // read in chunks
    uint64_t cap = 4096;
    char *buf = (char*)rt_alloc(cap);
    uint64_t total = 0;
    while (1) {
        if (total + 4096 > cap) {
            cap *= 2;
            char *nb = (char*)rt_alloc(cap);
            for (uint64_t i = 0; i < total; i++) nb[i] = buf[i];
            buf = nb;
        }
        long n = syscall3(0, fd, (long)(buf + total), 4096); // read
        if (n <= 0) break;
        total += n;
    }
    syscall1(3, fd); // close
    return str_new(buf, total);
}

// --- Join helper for योजय with string arg ---
char *rt_str_append(char *list, char *s) {
    rt_list_append(list, (uint64_t)s);
    return list;
}
