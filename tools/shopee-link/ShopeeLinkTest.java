package com.example.fxproject.ext;

import com.android.ddmlib.IDevice;
import javafx.application.Platform;
import javafx.fxml.FXMLLoader;
import javafx.scene.*;
import javafx.scene.control.*;
import javafx.scene.layout.*;
import javafx.stage.Stage;
import java.lang.reflect.Proxy;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import javafx.scene.image.WritableImage;
import java.awt.image.BufferedImage;
import javax.imageio.ImageIO;

public final class ShopeeLinkTest {
    static final String LINK = "https://shopee.vn/m/USQ326?mmp_pid=an_17358110208&x=one%20two";
    static void check(boolean condition,String message) { if(!condition) throw new AssertionError(message); }
    static <T> T fx(Callable<T> work) throws Exception {
        CompletableFuture<T> result = new CompletableFuture<>();
        Platform.runLater(() -> { try { result.complete(work.call()); } catch(Throwable e) { result.completeExceptionally(e); } });
        return result.get(15,TimeUnit.SECONDS);
    }
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("shopee-link-test-");
        System.setProperty("pchanger.root",root.toString());
        check(ShopeeLink.validate("  " + LINK + "  ").equals(LINK),"Preserve exact query");
        for(String invalid : Arrays.asList("", LINK+"\n"+LINK,"https://shopee.vn.evil.test/","javascript:alert(1)","https://example.com/","https://user@shopee.vn/")) {
            try { ShopeeLink.validate(invalid); throw new AssertionError("Accepted invalid link"); }
            catch(IllegalArgumentException expected) {}
        }
        ShopeeLink.save(root,LINK); check(ShopeeLink.load(root).equals(LINK),"Persist one link");
        List<String> commands = new ArrayList<>();
        AdbWifiConnection connection = new AdbWifiConnection((arguments,input) -> {
            if(arguments.equals(Collections.singletonList("devices"))) return "List of devices attached\nCURRENT device\nOTHER device\n";
            check(arguments.equals(Arrays.asList("-s","CURRENT","shell","sh")),"Wrong ADB target: "+arguments);
            commands.add(input);
            if(input.startsWith("getprop sys.boot_completed")) return "1\n";
            if(input.startsWith("getprop ro.twrp.version")) return "\n";
            return "Starting: Intent { act=android.intent.action.VIEW pkg=com.shopee.vn }\n";
        }, key -> { check(key.equals("DEVICE-KEY"),"Wrong stable key"); return "CURRENT"; });
        ShopeeLink.open(connection,"DEVICE-KEY","OLD-SERIAL",LINK);
        check(commands.size()==3 && commands.get(2).equals(ShopeeLink.command(LINK)+"\n"),"Open exact URL once");
        AtomicInteger starts = new AtomicInteger();
        AdbWifiConnection missing = new AdbWifiConnection((arguments,input) -> {
            if(arguments.equals(Collections.singletonList("devices"))) return "CURRENT device\n";
            if(input.startsWith("getprop sys.boot_completed")) return "1\n";
            if(input.startsWith("getprop ro.twrp.version")) return "\n";
            starts.incrementAndGet(); return "Error: Activity not started, unable to resolve Intent\n";
        }, key -> "CURRENT");
        try { ShopeeLink.open(missing,"DEVICE-KEY","OLD",LINK); throw new AssertionError("Missing app reported success"); }
        catch(java.io.IOException expected) { check(starts.get()==1,"Unexpected launches"); }
        ShopeeLink.save(root,"");
        Platform.startup(() -> {});
        CountDownLatch clicked = new CountDownLatch(1);
        AtomicInteger clicks = new AtomicInteger();
        ShopeeLinkUi.launcher = (key,serial,url) -> {
            check(key.equals("UI-KEY") && serial.equals("UI-SERIAL") && url.equals(LINK),"UI forwarded wrong device/link");
            clicks.incrementAndGet(); clicked.countDown();
        };
        try {
            fx(() -> {
                Platform.setImplicitExit(false);
                Parent form = FXMLLoader.load(ShopeeLinkTest.class.getResource("/com/example/fxproject/fxml/hello-view.fxml"));
                Stage owner = new Stage(); owner.setScene(new Scene(form,1069,850));
                DeviceWifiUi.install(owner); DeviceWifiUi.install(owner);
                owner.show(); form.applyCss(); form.layout();
                check(form.lookupAll("#otisShopeeLink").size()==1,"Exactly one input");
                TextField field=(TextField)form.lookup("#otisShopeeLink"); field.setText(LINK);
                VBox card = FXMLLoader.load(ShopeeLinkTest.class.getResource("/com/example/fxproject/fxml/itemDeviceExist.fxml"));
                IDevice device=(IDevice)Proxy.newProxyInstance(IDevice.class.getClassLoader(),new Class<?>[]{IDevice.class},(p,m,a) -> {
                    if(m.getName().equals("getSerialNumber")) return "UI-SERIAL";
                    throw new AssertionError("Unexpected device operation: "+m);
                });
                DeviceWifiUi.attach(card,device,"UI-KEY"); DeviceWifiUi.attach(card,device,"UI-KEY");
                Button button=(Button)card.lookup("#otisShopeeButton"); Node wifi=card.lookup("#pchangerWifiButton");
                check(button!=null && card.lookupAll("#otisShopeeButton").size()==1,"Missing/duplicate Shopee button");
                check(((HBox)button.getParent()).getChildren().indexOf(button)==((HBox)wifi.getParent()).getChildren().indexOf(wifi),"Button not aligned above Wi-Fi");
                ((VBox)form.lookup("#vItemHolder")).getChildren().add(card);
                owner.show(); form.applyCss(); form.layout();
                if(args.length>0) {
                    WritableImage image=owner.getScene().snapshot(null);
                    BufferedImage png=new BufferedImage((int)image.getWidth(),(int)image.getHeight(),BufferedImage.TYPE_INT_ARGB);
                    for(int y=0;y<png.getHeight();y++)for(int x=0;x<png.getWidth();x++)png.setRGB(x,y,image.getPixelReader().getArgb(x,y));
                    ImageIO.write(png,"png",Paths.get(args[0]).toFile());
                }
                button.fire(); return null;
            });
            check(clicked.await(10,TimeUnit.SECONDS),"Button did not open link");
            check(clicks.get()==1 && ShopeeLink.load(root).equals(LINK),"Expected one launch and persisted current link");
            fx(() -> { for(javafx.stage.Window window:new ArrayList<>(Stage.getWindows())) window.hide(); return null; });
        } finally { Platform.exit(); }
        System.out.println("PASS one field/button, exact URL/query, per-device ADB routing, persistence, missing-app error, duplicate hooks and Wi-Fi alignment");
    }
}
