#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "first.h"
#include "second.h"

/* Two Ocean libraries in one C program: each initializes before its first
   extern func runs, sees this program's arguments in os.Args, and runs its
   own threads and synchronization. */
int main(int argc, char **argv) {
    if (first_argc() != argc || second_argc() != argc) { puts("os.Args length"); return 1; }
    for (int i = 0; i < argc; i++) {
        if (first_arg_length(i) != (int32_t)strlen(argv[i])) { puts("os.Args contents"); return 1; }
    }
    if (first_work(8) != 36) { puts("first library threads"); return 1; }
    if (second_count(5) != 5 || second_count(3) != 8) { puts("second library threads"); return 1; }
    puts("ok");
    return 0;
}
