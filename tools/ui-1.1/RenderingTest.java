import com.example.fxproject.ext.*;
import com.android.ddmlib.IDevice;
import javafx.application.Platform;
import javafx.animation.AnimationTimer;
import javafx.css.PseudoClass;
import javafx.fxml.FXMLLoader;
import javafx.scene.*;
import javafx.scene.control.*;
import javafx.scene.layout.*;
import javafx.scene.image.WritableImage;
import javafx.stage.*;
import javax.imageio.ImageIO;
import java.awt.image.BufferedImage;
import java.lang.reflect.Proxy;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.jar.JarFile;

public final class RenderingTest {
    static void check(boolean ok,String reason) { if(!ok) throw new AssertionError(reason); }
    static CompletableFuture<Void> result=new CompletableFuture<>();
    public static void main(String[] args)throws Exception {
        System.setProperty("pchanger.root",Files.createTempDirectory("ui-1.1-test-").toString());
        try(JarFile jar=new JarFile(args[0])) { check("1.1".equals(jar.getManifest().getMainAttributes().getValue("Implementation-Version")),"Release metadata"); }
        Platform.startup(() -> {});
        Platform.runLater(() -> {
            try {
                AnchorPane root=FXMLLoader.load(RenderingTest.class.getResource("/com/example/fxproject/fxml/hello-view.fxml"));
                root.setCache(true);root.setCacheHint(CacheHint.SPEED);
                Stage stage=new Stage();stage.initStyle(StageStyle.UNDECORATED);
                stage.setScene(new Scene(root,1069,850));
                stage.setTitle("OtisTX changer 1.1 test");
                OtisTXBranding.apply(stage);DeviceWifiUi.install(stage);
                stage.show();root.applyCss();root.layout();
                check(!root.isCache()&&root.getCacheHint()==CacheHint.DEFAULT,"Root bitmap caching still on");
                check(stage.getScene().getFill().equals(UiRendering.background()),"Scene must be opaque");
                check(((Label)root.lookup("#tvVersion")).getText().equals("Version: 1.1"),"Visible release version");
                VBox card=FXMLLoader.load(RenderingTest.class.getResource("/com/example/fxproject/fxml/itemDeviceExist.fxml"));
                IDevice device=(IDevice)Proxy.newProxyInstance(IDevice.class.getClassLoader(),new Class<?>[]{IDevice.class},(p,m,a)->{
                    if(m.getName().equals("getSerialNumber"))return "UI-TEST";
                    throw new AssertionError("No device IO during presentation test");
                });
                DeviceWifiUi.attach(card,device,"UI-TEST-KEY");
                ((VBox)root.lookup("#vItemHolder")).getChildren().add(card);
                root.applyCss();root.layout();
                List<Button> buttons=new ArrayList<>();
                for(Node node:card.lookupAll(".button"))if(node instanceof Button)buttons.add((Button)node);
                check(buttons.size()==8,"Keep all device actions including Shopee/Wi-Fi");
                for(Button button:buttons)if(button.getTooltip()!=null) {
                    check(button.getTooltip().getShowDelay().toMillis()==450,"Tooltip delay not applied");
                    check(button.getTooltip().getStyle().contains("-fx-effect:null"),"Tooltip shadow remains");
                }
                final List<Long> intervals=new ArrayList<>();
                new AnimationTimer() {
                    long started,last;int tick;
                    public void handle(long now) {
                        try {
                            if(started==0)started=now;
                            if(last>0&&now-started>500_000_000L)intervals.add(now-last);
                            last=now;
                            Button button=buttons.get(tick++%buttons.size());
                            button.pseudoClassStateChanged(PseudoClass.getPseudoClass("hover"),(tick%2)==0);
                            if((tick%2)==0)button.arm();else button.disarm();
                            if(now-started<3_000_000_000L)return;
                            stop();for(Button b:buttons){b.disarm();b.pseudoClassStateChanged(PseudoClass.getPseudoClass("hover"),false);}
                            root.applyCss();root.layout();
                            WritableImage image=stage.getScene().snapshot(null);
                            BufferedImage png=new BufferedImage((int)image.getWidth(),(int)image.getHeight(),BufferedImage.TYPE_INT_ARGB);
                            for(int y=0;y<png.getHeight();y++)for(int x=0;x<png.getWidth();x++)png.setRGB(x,y,image.getPixelReader().getArgb(x,y));
                            ImageIO.write(png,"png",Paths.get(args[1]).toFile());
                            check(intervals.size()>20,"Too few UI pulses");Collections.sort(intervals);
                            double median=intervals.get(intervals.size()/2)/1_000_000.0;
                            double p95=intervals.get((int)(intervals.size()*.95))/1_000_000.0;
                            System.out.printf(Locale.ROOT,"PASS UI 1.1: opaque/direct rendering, tooltip styles, eight actions; hover/press pulses=%d medianMs=%.2f p95Ms=%.2f%n",intervals.size(),median,p95);
                            check(median<40&&p95<100,"UI pulses are too slow");
                            stage.close();result.complete(null);
                        }catch(Throwable error){stop();stage.close();result.completeExceptionally(error);}
                    }
                }.start();
            }catch(Throwable error){result.completeExceptionally(error);}
        });
        try { result.get(30,TimeUnit.SECONDS); }
        finally { Platform.exit(); }
    }
}
