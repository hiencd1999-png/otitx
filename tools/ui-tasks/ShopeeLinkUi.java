package com.example.fxproject.ext;

import com.android.ddmlib.IDevice;
import javafx.animation.PauseTransition;
import javafx.application.Platform;
import javafx.scene.Node;
import javafx.scene.Parent;
import javafx.scene.control.*;
import javafx.scene.layout.*;
import javafx.scene.paint.Color;
import javafx.scene.shape.SVGPath;
import javafx.stage.Stage;
import javafx.util.Duration;
import java.nio.file.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

public final class ShopeeLinkUi {
    private static TextField input;
    private static Label status;
    private static final AtomicLong revision = new AtomicLong();
    private static boolean applyingLoad;
    private static volatile String persisted;
    private static final ExecutorService files = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r,"otistx-shopee-file"); t.setDaemon(true); return t;
    });
    interface Store { String load(Path root) throws Exception; void save(Path root,String text) throws Exception; }
    static Store store = new Store() {
        public String load(Path root) throws Exception { return ShopeeLink.load(root); }
        public void save(Path root,String text) throws Exception { ShopeeLink.save(root,text); }
    };
    private static final ConcurrentMap<String,AtomicBoolean> busy = new ConcurrentHashMap<>();
    private static final ExecutorService workers = Executors.newCachedThreadPool(r -> {
        Thread t = new Thread(r, "otistx-shopee-link"); t.setDaemon(true); return t;
    });
    interface Launcher { void open(String key, String serial, String url) throws Exception; }
    static Launcher launcher = (key, serial, url) -> ShopeeLink.open(new AdbWifiConnection(root()), key, serial, url);
    private static Path root() { return Paths.get(System.getProperty("pchanger.root", System.getProperty("user.dir"))); }
    private static Node find(Node node, String id) {
        if (node == null || id.equals(node.getId())) return node;
        if (node instanceof TabPane) for (Tab tab : ((TabPane)node).getTabs()) {
            Node found = find(tab.getContent(),id); if (found != null) return found;
        }
        if (node instanceof ScrollPane) return find(((ScrollPane)node).getContent(),id);
        if (node instanceof Parent) for (Node child : ((Parent)node).getChildrenUnmodifiable()) {
            Node found = find(child,id); if (found != null) return found;
        }
        return null;
    }
    public static void install(Stage owner) {
        if (owner.getScene() == null) return;
        Node field = find(owner.getScene().getRoot(),"otisShopeeLink");
        if (!(field instanceof TextField) || field.getProperties().putIfAbsent("shopee-installed", true) != null) return;
        input = (TextField)field;
        status = (Label)find(owner.getScene().getRoot(),"otisShopeeLinkStatus");
        TextField target = input;
        long loading = revision.incrementAndGet();
        Path folder = root();
        files.execute(() -> {
            try {
                String text = store.load(folder); persisted = text;
                Platform.runLater(() -> {
                    if (input != target || revision.get() != loading) return;
                    applyingLoad = true;
                    try { target.setText(text); } finally { applyingLoad = false; }
                });
            } catch(Exception error) {
                Platform.runLater(() -> { if(input==target && revision.get()==loading) message(error.getMessage(),true); });
            }
        });
        PauseTransition save = new PauseTransition(Duration.millis(350));
        save.setOnFinished(e -> save());
        input.textProperty().addListener((observable, before, after) -> {
            if(!applyingLoad) { revision.incrementAndGet(); save.playFromStart(); }
        });
        input.setOnAction(e -> save());
    }
    private static void save() {
        try {
            String value=input.getText().trim();
            if(!value.isEmpty()) value=ShopeeLink.validate(value);
            persist(value,revision.get());
        } catch (Exception error) { message(error.getMessage(), true); }
    }
    private static CompletableFuture<Void> persist(String value,long generation) {
        Path folder=root();
        CompletableFuture<Void> saved = CompletableFuture.runAsync(() -> {
                    try { if(!value.equals(persisted)) { store.save(folder,value); persisted=value; } }
                    catch(Exception error) { throw new CompletionException(error); }
                }, files);
        saved.whenComplete((ignored,failure) -> Platform.runLater(() -> {
            if(generation!=revision.get())return;
            if(failure!=null)message(failure.getCause()==null?failure.getMessage():failure.getCause().getMessage(),true);
            else message(value.isEmpty()?"Nhập link rồi bấm biểu tượng Shopee trên thẻ máy.":"Đã lưu link Shopee.",false);
        }));
        return saved;
    }
    private static void message(String text, boolean error) {
        if (status != null) {
            status.setText(text); status.setStyle("-fx-font-size: 11; -fx-text-fill: " + (error ? "#ff8c7a" : "#9db0c8") + ";");
        }
    }
    public static Node icon() {
        Pane pane = new Pane(); pane.setMinSize(24,24); pane.setPrefSize(24,24); pane.setMaxSize(24,24);
        SVGPath bag = new SVGPath();
        bag.setContent("M4 8 L20 8 L21 23 L3 23 Z M8 8 L8 6 C8 0 16 0 16 6 L16 8");
        bag.setFill(Color.TRANSPARENT); bag.setStroke(Color.WHITE); bag.setStrokeWidth(1.7);
        Label s = new Label("S"); s.setStyle("-fx-text-fill:white; -fx-font-size:15; -fx-font-weight:bold; -fx-background-color:transparent;");
        s.relocate(8,7); pane.getChildren().addAll(bag,s); return pane;
    }
    public static void attach(VBox card, IDevice device, String key) {
        if (!Platform.isFxApplicationThread()) { Platform.runLater(() -> attach(card,device,key)); return; }
        if (card == null || device == null || card.lookup("#otisShopeeButton") != null) return;
        Node wifi = card.lookup("#pchangerWifiButton");
        if (!(wifi instanceof Button) || !(wifi.getParent() instanceof HBox)) return;
        HBox row = card.getChildren().stream().filter(n -> n instanceof HBox && n != wifi.getParent())
                .map(n -> (HBox)n).filter(n -> n.getChildren().size() == 3 && n.getChildren().stream().allMatch(c -> c instanceof Button))
                .findFirst().orElse(null);
        if (row == null) return;
        Button button = new Button(); button.setId("otisShopeeButton"); button.setGraphic(icon());
        button.setMinSize(40,40); button.setPrefSize(40,40); button.setMaxSize(40,40);
        button.setStyle("-fx-background-color:#ee4d2d; -fx-background-radius:50; -fx-padding:7;");
        button.setAccessibleText("Mở link Shopee đã nhập trên máy này");
        button.setTooltip(new Tooltip("Mở Shopee với link trong ô Link Shopee"));
        String serial = device.getSerialNumber();
        AtomicBoolean running = busy.computeIfAbsent(key == null || key.isEmpty() ? serial : key, k -> new AtomicBoolean());
        button.setOnAction(e -> {
            if (input == null) return;
            final String url;
            try { url = ShopeeLink.validate(input.getText()); }
            catch (IllegalArgumentException error) { input.requestFocus(); message(error.getMessage(),true); return; }
            if (!running.compareAndSet(false,true)) return;
            button.setDisable(true); message("Đang mở link Shopee…",false);
            persist(url,revision.get()).whenComplete((ignored,saveError) -> {
                if(saveError!=null) {
                    running.set(false); Platform.runLater(() -> button.setDisable(false)); return;
                }
                workers.execute(() -> {
                try { launcher.open(key,serial,url); Platform.runLater(() -> message("Đã mở link trong Shopee.",false)); }
                catch (Exception error) { Platform.runLater(() -> message(error.getMessage(),true)); }
                finally { running.set(false); Platform.runLater(() -> button.setDisable(false)); }
                });
            });
        });
        row.getChildren().add(button);
        UiRendering.card(card);
    }
}
