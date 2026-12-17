package com.yuri.onscripter;

import android.app.Activity;
import android.content.Intent;
import android.content.res.AssetManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.StatFs;
import android.view.Gravity;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Properties;

/**
 * Single-game launcher for a GalPort standalone APK.
 *
 * On first launch it copies assets/galport/game to the app-specific external
 * files directory, then starts the ONScripter Yuri engine activity with the
 * same arguments its normal UI would supply.
 */
public class GalPortLauncher extends Activity {
    private static final String TAG = "GalPortLauncher";
    private static final String ASSET_GAME = "galport/game";
    private static final String ASSET_CONFIG = "galport/config.properties";
    private static final String MARKER_NAME = ".galport_ready";
    private static final String ENGINE_ACTIVITY = "com.yuri.onscripter.ONScripter";

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Properties config = new Properties();

    private TextView titleView;
    private TextView statusView;
    private ProgressBar progressBar;
    private File gameDir;
    private File saveDir;
    private File markerFile;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(buildUi());
        loadConfig();

        String gameName = config.getProperty("game_name", "GalPort");
        titleView.setText(gameName);

        File ext = getExternalFilesDir(null);
        if (ext == null) {
            showError("无法访问应用专属存储目录。");
            return;
        }
        gameDir = new File(ext, "game");
        saveDir = new File(ext, "save");
        markerFile = new File(ext, MARKER_NAME);

        if (isPrepared()) {
            startGame();
            return;
        }
        if (markerFile.exists()) {
            markerFile.delete();
        }
        statusView.setText("首次运行：正在准备游戏数据…");
        startCopy();
    }

    private LinearLayout buildUi() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER);
        root.setPadding(48, 48, 48, 48);

        titleView = new TextView(this);
        titleView.setTextSize(24);
        titleView.setGravity(Gravity.CENTER);
        root.addView(titleView);

        statusView = new TextView(this);
        statusView.setTextSize(16);
        statusView.setGravity(Gravity.CENTER);
        statusView.setPadding(0, 24, 0, 24);
        root.addView(statusView);

        progressBar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progressBar.setMax(100);
        root.addView(
                progressBar,
                new LinearLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT,
                        ViewGroup.LayoutParams.WRAP_CONTENT));
        return root;
    }

    private void loadConfig() {
        try (InputStream in = getAssets().open(ASSET_CONFIG);
             Reader reader = new InputStreamReader(in, StandardCharsets.UTF_8)) {
            config.load(reader);
        } catch (IOException e) {
            config.setProperty("error", "无法读取 galport/config.properties: " + e.getMessage());
        }
    }

    private boolean isPrepared() {
        if (!markerFile.isFile() || !new File(gameDir, "0.txt").isFile()) {
            return false;
        }
        String expected = config.getProperty("game_id", "")
                + "|" + config.getProperty("data_version", "");
        try {
            String actual = readText(markerFile);
            return expected.equals(actual);
        } catch (IOException e) {
            return false;
        }
    }

    private void startCopy() {
        new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    prepareData();
                    writeMarker();
                    handler.post(new Runnable() {
                        @Override
                        public void run() {
                            startGame();
                        }
                    });
                } catch (Exception e) {
                    final String message = "数据准备失败: " + e.getMessage();
                    handler.post(new Runnable() {
                        @Override
                        public void run() {
                            showError(message);
                        }
                    });
                }
            }
        }, "GalPortCopy").start();
    }

    private void prepareData() throws IOException {
        long required = parseLong(config.getProperty("required_bytes", "0"));
        if (gameDir.exists() && !deleteRecursive(gameDir)) {
            throw new IOException("无法清理旧的游戏数据目录");
        }
        if (!gameDir.mkdirs()) {
            throw new IOException("无法创建游戏数据目录");
        }
        if (required > 0) {
            StatFs stat = new StatFs(gameDir.getAbsolutePath());
            if (stat.getAvailableBytes() < required) {
                throw new IOException(
                        "手机可用空间不足，至少需要 "
                                + required
                                + " 字节，可用 "
                                + stat.getAvailableBytes()
                                + " 字节");
            }
        }

        AssetManager assets = getAssets();
        final int total = countAssets(assets, ASSET_GAME);
        final int[] done = {0};
        handler.post(new Runnable() {
            @Override
            public void run() {
                progressBar.setMax(Math.max(1, total));
                statusView.setText("正在准备游戏数据 (0/" + total + ")");
            }
        });
        copyAssetTree(assets, ASSET_GAME, gameDir, done, total) ;
    }

    private int countAssets(AssetManager assets, String path) throws IOException {
        String[] children = assets.list(path);
        if (children == null || children.length == 0) {
            return 1;
        }
        int count = 0;
        for (String child : children) {
            count += countAssets(assets, path + "/" + child);
        }
        return count;
    }

    private void copyAssetTree(
            AssetManager assets,
            String assetPath,
            File targetDir,
            final int[] done,
            final int total)
            throws IOException {
        String[] children = assets.list(assetPath);
        if (children == null || children.length == 0) {
            copyAssetFile(assets, assetPath, targetDir, done, total);
            return;
        }
        if (!targetDir.exists() && !targetDir.mkdirs()) {
            throw new IOException("无法创建目录: " + targetDir);
        }
        for (String child : children) {
            String childAsset = assetPath + "/" + child;
            String[] grandchildren = assets.list(childAsset);
            if (grandchildren != null && grandchildren.length > 0) {
                File childDir = new File(targetDir, child);
                copyAssetTree(assets, childAsset, childDir, done, total);
            } else {
                File targetFile = new File(targetDir, child);
                copyAssetFile(assets, childAsset, targetFile, done, total);
            }
        }
    }

    private void copyAssetFile(
            AssetManager assets,
            String assetPath,
            File targetFile,
            final int[] done,
            final int total)
            throws IOException {
        File parent = targetFile.getParentFile();
        if (parent != null && !parent.exists() && !parent.mkdirs()) {
            throw new IOException("无法创建目录: " + parent);
        }
        try (InputStream in = assets.open(assetPath);
             OutputStream out = new FileOutputStream(targetFile)) {
            byte[] buffer = new byte[64 * 1024];
            int read;
            while ((read = in.read(buffer)) != -1) {
                out.write(buffer, 0, read);
            }
        }
        done[0]++;
        final int current = done[0];
        final String fileName = targetFile.getName();
        handler.post(new Runnable() {
            @Override
            public void run() {
                progressBar.setProgress(current);
                statusView.setText("正在准备游戏数据 (" + current + "/" + total + "): " + fileName);
            }
        });
    }

    private void startGame() {
        if (saveDir != null) {
            //noinspection ResultOfMethodCallIgnored
            saveDir.mkdirs();
        }
        ArrayList<String> args = new ArrayList<>();
        args.add("--root");
        args.add(gameDir.getAbsolutePath());
        args.add("--font");
        args.add(new File(gameDir, "default.ttf").getAbsolutePath());
        args.add("--enc:" + config.getProperty("encoding", "gbk"));
        args.add("--fullscreen");
        if (saveDir != null) {
            args.add("--save-dir");
            args.add(saveDir.getAbsolutePath());
        }

        Intent intent = new Intent();
        intent.setClassName(this, ENGINE_ACTIVITY);
        intent.putStringArrayListExtra("gameargs", args);
        intent.putExtra("ignorecutout", true);
        startActivity(intent);
        finish();
    }

    private void showError(String message) {
        statusView.setText(message);
        progressBar.setVisibility(android.view.View.GONE);
    }

    private void writeMarker() throws IOException {
        String expected = config.getProperty("game_id", "")
                + "|" + config.getProperty("data_version", "");
        try (FileOutputStream out = new FileOutputStream(markerFile)) {
            out.write(expected.getBytes(StandardCharsets.UTF_8));
        }
    }

    private static String readText(File file) throws IOException {
        try (FileInputStream in = new FileInputStream(file);
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int read;
            while ((read = in.read(buffer)) != -1) {
                out.write(buffer, 0, read);
            }
            return new String(out.toByteArray(), StandardCharsets.UTF_8).trim();
        }
    }

    private static long parseLong(String value) {
        try {
            return Long.parseLong(value);
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    private static boolean deleteRecursive(File file) {
        if (!file.exists()) {
            return true;
        }
        if (file.isDirectory()) {
            File[] children = file.listFiles();
            if (children != null) {
                for (File child : children) {
                    if (!deleteRecursive(child)) {
                        return false;
                    }
                }
            }
        }
        return file.delete();
    }
}
