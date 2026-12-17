/* sum - checksum a file		Author: Martin C. Atkins */

/*
 *	This program was written by:
 *		Martin C. Atkins,
 *		University of York,
 *		Heslington,
 *		York. Y01 5DD
 *		England
 *	and is released into the public domain, on the condition
 *	that this comment is always included without alteration.
 */
/* Stdio removed Alan Cox 2015 */
/* GB/UNIX SDCC adaptation: 512-byte static buffer, 16-bit rotating checksum,
 * incremental block count and division-free formatting. Upstream: https://github.com/EtchedPixels/FUZIX/blob/master/Applications/util/sum.c */

#include <fcntl.h>
#include <string.h>
#include <unistd.h>

#define BUFFER_SIZE (512)

int rc = 0;

static char default_arg[] = "-";
char *defargv[] = {default_arg, 0};

void error(const char *s, const char *f);
void sum(int fd, const char *fname);
void putd(int number, int fw, int zeros);

int main(int argc, char *argv[])
{
  register int fd;

  if (*++argv == 0) argv = defargv;
  for (; *argv; argv++) {
	if (argv[0][0] == '-' && argv[0][1] == '\0')
		fd = 0;
	else
		fd = open(*argv, O_RDONLY);

	if (fd == -1) {
		error("can't open ", *argv);
		rc = 1;
		continue;
	}
	sum(fd, (argc > 2) ? *argv : (char *) 0);
	if (fd != 0) close(fd);
  }
  return(rc);
}

void error(const char *s, const char *f)
{

  write(STDERR_FILENO,"sum: ", 5);
  write(STDERR_FILENO,s, strlen(s));

  if (f) write(STDERR_FILENO, f, strlen(f));
  write(STDERR_FILENO, "\n", 1);
}

void sum(int fd, const char *fname)
{
  static char buf[BUFFER_SIZE];
  register int i, n;
  unsigned used = 0;
  unsigned crc = 0;
  unsigned tmp, blks = 0;

  while ((n = read(fd, buf, BUFFER_SIZE)) > 0) {
	for (i = 0; i < n; i++) {
		crc = (crc >> 1) + ((crc & 1) ? 0x8000 : 0);
		tmp = buf[i] & 0377;
		crc += tmp;
		crc &= 0xffff;
		if (++used == BUFFER_SIZE) { ++blks; used = 0; }
	}
  }

  if (n < 0) {
	if (fname)
		error("read error on ", fname);
	else
		error("read error", (char *) 0);
	rc = 1;
	return;
  }
  putd(crc, 5, 1);
  if (used) ++blks;
  putd(blks, 6, 0);
  if (fname) {
    write(1, " ", 1);
    write(1, fname, strlen(fname));
  }
  write(1, "\n", 1);
}

void putd(int number, int fw, int zeros)
{
/* Put a decimal number, in a field width, to stdout. */

  static const unsigned divisors[] = {10000, 1000, 100, 10, 1};
  unsigned num = (unsigned) number;
  unsigned i, digit, seen = 0;
  if (fw == 6) write(1, " ", 1);
  for (i = 0; i < 5; ++i) {
    char c;
    digit = 0;
    while (num >= divisors[i]) { num -= divisors[i]; ++digit; }
    if (digit || seen || i == 4 || zeros) { c = '0' + digit; seen = 1; }
    else c = ' ';
    write(1, &c, 1);
  }
}
