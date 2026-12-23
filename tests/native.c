/* Runs the focus peaking core of the camera app on a PC, on a 640x426 image in the camera's format.
     gcc -O2 -o native native.c
     ./native in.raw out.raw <images> <base> <B, or -1 = automatic>
   Prints the statistics and the marks inside each half of the image. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32;
#include "../apps/peaking/peak.h"
static u32 no_clock(void) { return 0; }
int main(int argc, char **argv)
{
    static u8 in[640 * 426 * 2], img[sizeof in];
    static pk_state s;
    if (argc != 6) return 2;
    FILE *f = fopen(argv[1], "rb");
    if (!f || fread(in, 1, sizeof in, f) != sizeof in) return 1;
    fclose(f);
    int n = atoi(argv[3]), kb = atoi(argv[5]); u32 marks = 0, half[2] = { 0, 0 };
    s.base = (u32)atoi(argv[4]); s.kauto = kb < 0; s.kb = kb < 0 ? 10 : (u32)kb; s.color = 0xF05A5151;
    pk_reset(&s, 426);
    for (int i = 0; i < n; i++) { memcpy(img, in, sizeof in); marks = pk_frame(&s, img, no_clock); }
    for (u32 k = 0; k < PK_NS; k++) for (u32 i = 0; i < s.n[k]; i++) half[pk_list[k][i] % 640 >= 320]++;
    f = fopen(argv[2], "wb"); fwrite(img, 1, sizeof img, f); fclose(f);
    printf("marks %u left %u right %u median %u overflow %u\n", marks, half[0], half[1], s.med, s.overflow);
    return 0;
}
