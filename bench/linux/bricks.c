/* the studio's brick breaker, in C: the same work to compile */
typedef unsigned char u8; typedef unsigned int u32;
extern int mouse_x(void), key_down(int); extern void next_frame(void), clear_screen(u32), draw_rect(int,int,int,int,u32), draw_disc(int,int,int,u32), draw_text(int,int,const char*,u32), print_int(int);
enum { COLS = 10, ROWS = 6, PAD = 64, WIDTH = 400 };
struct Ball { double x, y, dx, dy; };
static u8 wall[ROWS][COLS]; static int score, lives = 3;
static u32 color_of(int row) { static const u32 colors[ROWS] = {0xD4573B,0xE8864A,0xF2A33A,0x6CC38A,0x4E8FB8,0x8A5A83}; return colors[row]; }
static void build(void) { for (int r = 0; r < ROWS; r++) for (int c = 0; c < COLS; c++) wall[r][c] = 1; score = 0; lives = 3; }
static int hit(struct Ball b) {
  if (b.y < 30.0) return 0;
  int r = (int)(b.y - 30.0) / 16, c = (int)b.x / 40;
  if (r >= ROWS || c < 0 || c >= COLS || !wall[r][c]) return 0;
  wall[r][c] = 0; score++; return 1;
}
static double fabs_(double x) { return x < 0 ? -x : x; }
static void draw(struct Ball b, int pad) {
  clear_screen(0x10212A);
  for (int r = 0; r < ROWS; r++) for (int c = 0; c < COLS; c++) if (wall[r][c]) draw_rect(c * 40 + 2, 30 + r * 16, 36, 12, color_of(r));
  draw_rect(pad - PAD / 2, 280, PAD, 7, 0xF4F1EA); draw_disc((int)b.x, (int)b.y, 5, 0xF2A33A); print_int(score); print_int(lives); draw_text(8, 6, "score", 0xA9B6B8);
}
int main(void) {
  build(); int pad = 200; struct Ball ball = {200, 200, 1.6, 2.6}; int last = mouse_x();
  for (;;) {
    if (key_down(0)) pad = pad < 6 ? 0 : pad - 6;
    if (key_down(1)) pad = pad > WIDTH - 6 ? WIDTH : pad + 6;
    if (mouse_x() != last) { last = mouse_x(); pad = last; }
    ball.x += ball.dx; ball.y += ball.dy;
    if (ball.x < 5) ball.dx = fabs_(ball.dx);
    if (ball.x > 395) ball.dx = -fabs_(ball.dx);
    if (ball.y < 26) ball.dy = fabs_(ball.dy);
    if (hit(ball)) ball.dy = -ball.dy;
    double gap = ball.x - pad;
    if (ball.y > 274 && ball.y < 286 && fabs_(gap) < 38) { ball.dy = -fabs_(ball.dy); ball.dx = gap / 12; }
    if (ball.y > 300 && lives > 0) { lives--; print_int(lives); ball = (struct Ball){200, 200, 1.6, 2.6}; }
    draw(ball, pad);
    if (lives == 0 || score == 60) { draw_text(120, 150, score == 60 ? "won" : "lost", 0xF4F1EA); while (!key_down(4)) next_frame(); build(); }
    next_frame();
  }
}
