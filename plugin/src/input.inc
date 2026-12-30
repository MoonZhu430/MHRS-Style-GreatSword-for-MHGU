/* Input polling copied from the hammer pad helper. B1 only reads; it does
 * not consume buttons or replace Guild Great Sword commands. */
enum {
    PAD_SINGLETON=0x2126888, PAD_SLOT=0x6b60, PAD_STRIDE=0xb50,
    PAD_HELD=0x1d0, PAD_PRESSED=0x1e0,
    PAD_L=0x100, PAD_R=0x200, PAD_ZL=0x400, PAD_ZR=0x800,
    PAD_X=0x1000, PAD_A=0x2000, PAD_B=0x4000, PAD_Y=0x8000
};
static Word pad(void){
    Word p=U(base,PAD_SINGLETON);
    return p&&U(p,PAD_SLOT)<9?p+U(p,PAD_SLOT)*PAD_STRIDE:0;
}
static Word pad_held(void){
    Word p=pad();
    return p?U(p,PAD_HELD):0;
}
static Word pad_pressed(void){
    Word p=pad();
    return p?U(p,PAD_PRESSED):0;
}
static void poll_input(void){
    static int logged;
    Word pressed=pad_pressed();
    if(logged||!pressed)return;
    logged=1;
    forge_log(1,"[greatsword] input hook ready held=%x pressed=%x",pad_held(),pressed);
}
