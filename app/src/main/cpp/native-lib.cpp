#include <jni.h>
#include <sys/utsname.h>
#include <string>

extern "C" JNIEXPORT jstring JNICALL
Java_com_rootlab_recon_ReconService_nativeUname(JNIEnv* env, jobject) {
    struct utsname u;
    if (uname(&u) < 0) return env->NewStringUTF("");
    std::string out = std::string(u.sysname) + " " + u.nodename + " " +
                      u.release + " " + u.version + " " + u.machine;
    return env->NewStringUTF(out.c_str());
}
