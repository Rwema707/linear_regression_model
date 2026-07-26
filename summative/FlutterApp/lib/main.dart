import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

void main() {
  runApp(const CO2PredictorApp());
}

class CO2PredictorApp extends StatelessWidget {
  const CO2PredictorApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'CO2 Emissions Predictor',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorSchemeSeed: const Color(0xFF2E7D32), // climate/environment green
        useMaterial3: true,
      ),
      home: const PredictionPage(),
    );
  }
}

class PredictionPage extends StatefulWidget {
  const PredictionPage({super.key});

  @override
  State<PredictionPage> createState() => _PredictionPageState();
}

class _PredictionPageState extends State<PredictionPage> {
  // TODO: replace with YOUR deployed Render URL once Task 2 is deployed, e.g.
  // 'https://co2-emissions-api-xxxx.onrender.com'
  static const String baseUrl = 'https://YOUR-RENDER-APP.onrender.com';

  final _formKey = GlobalKey<FormState>();
  final _engineSizeController = TextEditingController();
  final _cylindersController = TextEditingController();
  final _fuelCombController = TextEditingController();
  final _fuelTypeController = TextEditingController();

  bool _isLoading = false;
  String? _resultText;
  bool _isError = false;

  @override
  void dispose() {
    _engineSizeController.dispose();
    _cylindersController.dispose();
    _fuelCombController.dispose();
    _fuelTypeController.dispose();
    super.dispose();
  }

  Future<void> _predict() async {
    if (!_formKey.currentState!.validate()) {
      setState(() {
        _isError = true;
        _resultText = 'Please fix the highlighted fields before predicting.';
      });
      return;
    }

    setState(() {
      _isLoading = true;
      _resultText = null;
      _isError = false;
    });

    final requestBody = jsonEncode({
      'engine_size': double.parse(_engineSizeController.text),
      'cylinders': int.parse(_cylindersController.text),
      'fuel_consumption_comb': double.parse(_fuelCombController.text),
      'fuel_type': _fuelTypeController.text.trim().toUpperCase(),
    });

    try {
      final response = await http
          .post(
            Uri.parse('$baseUrl/predict'),
            headers: {'Content-Type': 'application/json'},
            body: requestBody,
          )
          .timeout(const Duration(seconds: 20));

      final data = jsonDecode(response.body);

      if (response.statusCode == 200) {
        final value = data['predicted_co2_emissions_g_per_km'];
        final modelUsed = data['model_used'];
        setState(() {
          _isError = false;
          _resultText = '$value g/km  (model: $modelUsed)';
        });
      } else {
        setState(() {
          _isError = true;
          _resultText = 'Error: ${data['detail'] ?? response.body}';
        });
      }
    } catch (e) {
      setState(() {
        _isError = true;
        _resultText = 'Could not reach the API. Check your connection or the '
            'baseUrl in main.dart.\n($e)';
      });
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  String? _numRangeValidator(String? value, double min, double max, String label) {
    if (value == null || value.trim().isEmpty) return '$label is required';
    final parsed = double.tryParse(value);
    if (parsed == null) return '$label must be a number';
    if (parsed < min || parsed > max) {
      return '$label must be between $min and $max';
    }
    return null;
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Vehicle CO2 Emissions Predictor')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Text(
                  'Enter the vehicle specs below to estimate its CO2 emissions (g/km).',
                  style: TextStyle(fontSize: 15, color: Colors.black54),
                ),
                const SizedBox(height: 24),

                // 1. Engine Size
                TextFormField(
                  controller: _engineSizeController,
                  keyboardType:
                      const TextInputType.numberWithOptions(decimal: true),
                  decoration: const InputDecoration(
                    labelText: 'Engine Size (L)',
                    hintText: 'e.g. 3.5   (valid range: 0.8 - 9.0)',
                    border: OutlineInputBorder(),
                  ),
                  validator: (v) => _numRangeValidator(v, 0.8, 9.0, 'Engine size'),
                ),
                const SizedBox(height: 16),

                // 2. Cylinders
                TextFormField(
                  controller: _cylindersController,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(
                    labelText: 'Cylinders',
                    hintText: 'e.g. 6   (valid range: 2 - 16)',
                    border: OutlineInputBorder(),
                  ),
                  validator: (v) => _numRangeValidator(v, 2, 16, 'Cylinders'),
                ),
                const SizedBox(height: 16),

                // 3. Combined fuel consumption
                TextFormField(
                  controller: _fuelCombController,
                  keyboardType:
                      const TextInputType.numberWithOptions(decimal: true),
                  decoration: const InputDecoration(
                    labelText: 'Combined Fuel Consumption (L/100km)',
                    hintText: 'e.g. 10.5   (valid range: 3.0 - 28.0)',
                    border: OutlineInputBorder(),
                  ),
                  validator: (v) =>
                      _numRangeValidator(v, 3.0, 28.0, 'Fuel consumption'),
                ),
                const SizedBox(height: 16),

                // 4. Fuel type
                TextFormField(
                  controller: _fuelTypeController,
                  textCapitalization: TextCapitalization.characters,
                  decoration: const InputDecoration(
                    labelText: 'Fuel Type',
                    hintText: 'D=Diesel, E=Ethanol(E85), X=Regular gas, Z=Premium gas',
                    border: OutlineInputBorder(),
                  ),
                  validator: (v) {
                    if (v == null || v.trim().isEmpty) {
                      return 'Fuel type is required';
                    }
                    final upper = v.trim().toUpperCase();
                    if (!['D', 'E', 'X', 'Z'].contains(upper)) {
                      return 'Must be one of D, E, X, Z';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: 28),

                // Predict button
                ElevatedButton(
                  onPressed: _isLoading ? null : _predict,
                  style: ElevatedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 16),
                  ),
                  child: _isLoading
                      ? const SizedBox(
                          height: 20,
                          width: 20,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Text('Predict', style: TextStyle(fontSize: 16)),
                ),
                const SizedBox(height: 24),

                // Output display area
                if (_resultText != null)
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(
                      color: _isError ? Colors.red.shade50 : Colors.green.shade50,
                      border: Border.all(
                        color:
                            _isError ? Colors.red.shade300 : Colors.green.shade300,
                      ),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          _isError ? 'Error' : 'Predicted CO2 Emissions',
                          style: TextStyle(
                            fontWeight: FontWeight.bold,
                            color: _isError
                                ? Colors.red.shade800
                                : Colors.green.shade800,
                          ),
                        ),
                        const SizedBox(height: 6),
                        Text(_resultText!, style: const TextStyle(fontSize: 16)),
                      ],
                    ),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
