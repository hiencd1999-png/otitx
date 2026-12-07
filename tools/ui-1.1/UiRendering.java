package com.example.fxproject.ext;

import javafx.scene.*;
import javafx.application.Platform;
import javafx.scene.control.*;
import javafx.scene.layout.VBox;
import javafx.scene.paint.Color;
import javafx.stage.Stage;
import javafx.util.Duration;

/** One-time presentation setup, without hover timers or scene-wide repaint loops. */
public final class UiRendering {
    private UiRendering() {}
    public static Color background() { return Color.web("#080f1d"); }
    public static void apply(Stage stage) {
        if (stage == null || stage.getScene() == null) return;
        Parent root = stage.getScene().getRoot();
        if (root.lookup("#otisTXBrand") == null) return;
        root.setCache(false); root.setCacheHint(CacheHint.DEFAULT);
        stage.getScene().setFill(background());
        Node version = root.lookup("#tvVersion");
        if (version instanceof Label) ((Label)version).setText("Version: 1.1");
        tooltips(root);
    }
    public static void card(VBox card) { if (card != null && Platform.isFxApplicationThread()) tooltips(card); }
    private static void tooltips(Parent root) {
        for (Node node : root.lookupAll(".button")) if (node instanceof ButtonBase) {
            ButtonBase button = (ButtonBase)node;
            if (button.getGraphic() != null) button.getGraphic().setMouseTransparent(true);
            Tooltip tip = button.getTooltip();
            if (tip == null || tip.getProperties().putIfAbsent("otis-ui-1.1",true) != null) continue;
            tip.setShowDelay(Duration.millis(450));
            tip.setHideDelay(Duration.millis(50));
            tip.setStyle("-fx-background-color:#172338; -fx-text-fill:#eaf5ff; -fx-background-insets:0; "
                    + "-fx-background-radius:4; -fx-border-color:#3b536e; -fx-border-radius:4; "
                    + "-fx-effect:null; -fx-padding:7 10; -fx-font-size:12;");
        }
    }
}
