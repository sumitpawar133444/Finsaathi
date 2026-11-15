package `in`.finsaathi.app

import android.appwidget.AppWidgetManager
import android.content.Context
import android.content.SharedPreferences
import android.net.Uri
import android.widget.RemoteViews
import es.antonborri.home_widget.HomeWidgetLaunchIntent
import es.antonborri.home_widget.HomeWidgetProvider

/** Home-screen "Money SOS" (spec §10): one tap opens the SOS screen with the microphone already listening. */
class SosWidgetProvider : HomeWidgetProvider() {
    override fun onUpdate(
        context: Context,
        appWidgetManager: AppWidgetManager,
        appWidgetIds: IntArray,
        widgetData: SharedPreferences,
    ) {
        // Must match sosWidgetUri in lib/core/launch.dart.
        val launch = HomeWidgetLaunchIntent.getActivity(context, MainActivity::class.java, Uri.parse("saathi://sos?mic=1"))
        for (id in appWidgetIds) {
            val views = RemoteViews(context.packageName, R.layout.sos_widget).apply {
                setOnClickPendingIntent(R.id.sos_widget_root, launch)
            }
            appWidgetManager.updateAppWidget(id, views)
        }
    }
}
