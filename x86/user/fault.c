/* Freestanding i386 program that faults on a page-zero read. */

int main(int argc, char **argv)
{
    volatile int *p = (volatile int *)0;

    (void)argc;
    (void)argv;
    return *p;
}
