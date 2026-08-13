package com.xiaoji.egggame.portraitpatch;

import android.content.Context;
import android.util.Log;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.util.LinkedHashMap;
import java.util.Map;

/** Restores the exact supported D-pad patch before GameHub initializes its PC engine. */
public final class PcEngineDpadPatchInstaller {
    private static final String TAG = "GameHubDpadFix";
    private static final String HOST_PACKAGE = "@@HOST_PACKAGE@@";
    private static final String PLUGIN_ID = "com.xiaoji.egggame.plugin.pcengine";
    private static final String UPSTREAM_SHA256 = "@@UPSTREAM_SHA256@@";
    private static final String PATCHED_SHA256 = "@@PATCHED_SHA256@@";
    private static final String PATCHED_ASSET = "pcengine_101_2_dpadfix.apk";

    private PcEngineDpadPatchInstaller() {}

    public static void install(Context context) {
        if (!HOST_PACKAGE.equals(context.getPackageName())) {
            return;
        }

        File filesDir = context.getFilesDir();
        File lockFile = new File(filesDir, ".pcengine-dpadfix.lock");
        try (RandomAccessFile lockAccess = new RandomAccessFile(lockFile, "rw");
             FileChannel lockChannel = lockAccess.getChannel();
             FileLock ignored = lockChannel.lock()) {
            installLocked(context, filesDir);
        } catch (Throwable error) {
            Log.e(TAG, "Patch check failed safely; the PC engine was left untouched", error);
        }
    }

    private static void installLocked(Context context, File filesDir) throws Exception {
        File identityFile = new File(filesDir, "pc_engine_active_plugin_identity");
        File activePlugin = new File(filesDir, "plugins/" + PLUGIN_ID + "/base.apk");
        File durablePlugin = new File(
                filesDir,
                "plugin_packages/" + PLUGIN_ID + "/" + PLUGIN_ID + "-101-2.apk");
        rejectSymlink(identityFile);
        rejectSymlink(activePlugin);
        rejectSymlink(durablePlugin);
        if (!identityFile.isFile() || !activePlugin.isFile()) {
            Log.d(TAG, "PC-engine is not installed yet");
            return;
        }

        String identityText = readText(identityFile);
        Map<String, String> identity = parseIdentity(identityText);
        if (!PLUGIN_ID.equals(identity.get("pluginId"))
                || !"101".equals(identity.get("versionCode"))
                || !"2".equals(identity.get("schemaVersion"))) {
            Log.w(TAG, "Refusing to patch an unknown PC-engine version");
            return;
        }

        String recordedHash = identity.get("sha256");
        if (!isAllowedHash(recordedHash)) {
            Log.w(TAG, "Refusing to patch an unexpected PC-engine identity hash");
            return;
        }

        String activeHash = sha256(activePlugin);
        if (!isAllowedHash(activeHash)) {
            Log.w(TAG, "Refusing to patch an unexpected PC-engine APK hash");
            return;
        }

        if (durablePlugin.isFile()) {
            String durableHash = sha256(durablePlugin);
            if (!isAllowedHash(durableHash)) {
                Log.w(TAG, "Refusing to patch an unexpected durable PC-engine APK hash");
                return;
            }
            replaceWithAssetIfNeeded(context, durablePlugin, durableHash);
        }

        replaceWithAssetIfNeeded(context, activePlugin, activeHash);
        if (!PATCHED_SHA256.equals(recordedHash)) {
            writeIdentityHash(identityFile, identityText, PATCHED_SHA256);
        }

        Log.i(TAG, "PC-engine 101-2 D-pad hold fix is active");
    }

    private static boolean isAllowedHash(String hash) {
        return UPSTREAM_SHA256.equals(hash) || PATCHED_SHA256.equals(hash);
    }

    private static void rejectSymlink(File file) throws IOException {
        if (Files.isSymbolicLink(file.toPath())) {
            throw new IOException("refusing symbolic-link target: " + file.getName());
        }
    }

    private static void replaceWithAssetIfNeeded(
            Context context, File target, String currentHash) throws Exception {
        if (PATCHED_SHA256.equals(currentHash)) {
            return;
        }

        File stagedPlugin = new File(target.getParentFile(), target.getName() + ".dpadfix.tmp");
        rejectSymlink(stagedPlugin);
        try {
            String stagedHash = copyAsset(context, stagedPlugin);
            if (!PATCHED_SHA256.equals(stagedHash)) {
                throw new IOException("embedded patch asset hash mismatch: " + stagedHash);
            }
            stagedPlugin.setReadable(true, false);
            stagedPlugin.setWritable(false, false);
            moveReplacing(stagedPlugin, target);
        } finally {
            if (stagedPlugin.exists() && !stagedPlugin.delete()) {
                Log.w(TAG, "Could not remove a staged plugin file");
            }
        }
        if (!PATCHED_SHA256.equals(sha256(target))) {
            throw new IOException("PC-engine APK hash mismatch after replacement: " + target);
        }
    }

    private static String copyAsset(Context context, File target) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream asset = context.getAssets().open(PATCHED_ASSET);
             BufferedInputStream input = new BufferedInputStream(asset);
             FileOutputStream fileOutput = new FileOutputStream(target, false);
             BufferedOutputStream output = new BufferedOutputStream(fileOutput)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                output.write(buffer, 0, count);
                digest.update(buffer, 0, count);
            }
            output.flush();
            fileOutput.getFD().sync();
        }
        return toHex(digest.digest());
    }

    private static void writeIdentityHash(File target, String text, String hash) throws Exception {
        String[] lines = text.split("\\n", -1);
        int replacements = 0;
        for (int index = 0; index < lines.length; index++) {
            if (lines[index].startsWith("sha256=")) {
                lines[index] = "sha256=" + hash;
                replacements++;
            }
        }
        if (replacements != 1) {
            throw new IOException("unexpected identity sha256 field count: " + replacements);
        }

        File temporary = new File(target.getParentFile(), target.getName() + ".dpadfix.tmp");
        rejectSymlink(temporary);
        try (FileOutputStream output = new FileOutputStream(temporary, false)) {
            output.write(String.join("\n", lines).getBytes(StandardCharsets.UTF_8));
            output.getFD().sync();
        }
        temporary.setReadable(true, true);
        temporary.setWritable(true, true);
        moveReplacing(temporary, target);
    }

    private static void moveReplacing(File source, File target) throws IOException {
        try {
            Files.move(
                    source.toPath(),
                    target.toPath(),
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException ignored) {
            Files.move(source.toPath(), target.toPath(), StandardCopyOption.REPLACE_EXISTING);
        }
    }

    private static String sha256(File file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (BufferedInputStream input = new BufferedInputStream(new FileInputStream(file))) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }
        return toHex(digest.digest());
    }

    private static String readText(File file) throws IOException {
        return new String(Files.readAllBytes(file.toPath()), StandardCharsets.UTF_8);
    }

    private static Map<String, String> parseIdentity(String text) throws IOException {
        Map<String, String> values = new LinkedHashMap<>();
        for (String line : text.split("\\n")) {
            int separator = line.indexOf('=');
            if (separator > 0) {
                String key = line.substring(0, separator).trim();
                String value = line.substring(separator + 1).trim();
                if (values.put(key, value) != null) {
                    throw new IOException("duplicate identity field: " + key);
                }
            }
        }
        return values;
    }

    private static String toHex(byte[] bytes) {
        char[] digits = "0123456789abcdef".toCharArray();
        char[] output = new char[bytes.length * 2];
        for (int index = 0; index < bytes.length; index++) {
            int value = bytes[index] & 0xff;
            output[index * 2] = digits[value >>> 4];
            output[index * 2 + 1] = digits[value & 0x0f];
        }
        return new String(output);
    }
}
