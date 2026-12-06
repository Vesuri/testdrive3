/* Adapted from Ultima Underworld src/main.cpp at be7b027 (manifest/references.tsv). */
#include "Td3.h"

int main(int argc, char** argv)
{
    (void)argc;
    (void)argv;
    Td3 td3;
    if (!td3.isRunnable()) {
        return 20; // AmigaDOS FAIL
    }
    td3.run();
    return 0;
}
