import 'package:geolocator/geolocator.dart';

class Coordinates {
  const Coordinates(this.lat, this.lng);

  final double lat;
  final double lng;
}

/// Roughly where the phone is, for "hospitals near me". Coarse only: the server rounds to about 100 m anyway.
abstract interface class LocationSource {
  /// Null when location is off, refused, or slow; the server then searches from the user's city centre.
  Future<Coordinates?> approximate();
}

class DeviceLocationSource implements LocationSource {
  const DeviceLocationSource();

  @override
  Future<Coordinates?> approximate() async {
    try {
      if (!await Geolocator.isLocationServiceEnabled()) return null;
      var permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) permission = await Geolocator.requestPermission();
      if (permission == LocationPermission.denied || permission == LocationPermission.deniedForever) return null;
      final position = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(accuracy: LocationAccuracy.low, timeLimit: Duration(seconds: 8)),
      );
      return Coordinates(position.latitude, position.longitude);
    } on Exception {
      return null;
    }
  }
}
